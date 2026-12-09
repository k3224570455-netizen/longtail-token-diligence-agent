"""CoinGecko API client (Pro API with public-API degraded mode).

Design notes:
- Standard library only (urllib), no third-party dependencies.
- If an API key is provided, requests go to the Pro base URL
  (https://pro-api.coingecko.com/api/v3) with the ``x-cg-pro-api-key`` header.
- Without a key, requests go to the public base URL
  (https://api.coingecko.com/api/v3). Coin endpoints work there, but the
  Onchain endpoints return HTTP 401 -- callers must treat those sections as
  "data unavailable" instead of failing the whole run.
- Built-in rate limiting (minimum interval between calls) and retry with
  exponential backoff on HTTP 429 / 5xx.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Optional

PRO_BASE_URL = "https://pro-api.coingecko.com/api/v3"
PUBLIC_BASE_URL = "https://api.coingecko.com/api/v3"

_RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class CoinGeckoError(Exception):
    """Raised when the CoinGecko API returns an error we cannot retry away."""

    def __init__(self, message: str, status: Optional[int] = None, url: str = ""):
        super().__init__(message)
        self.status = status
        self.url = url


@dataclass
class ApiResult:
    """One API response plus the provenance needed to cite it in a report."""

    data: Any
    endpoint: str  # e.g. "GET /coins/{id}"
    url: str  # full URL actually requested
    retrieved_at: str = ""  # filled by client, UTC ISO-8601


@dataclass
class CoinGeckoClient:
    api_key: Optional[str] = None
    max_retries: int = 4
    backoff_base: float = 2.0
    timeout: float = 30.0
    min_interval: Optional[float] = None  # seconds between calls
    _last_call_at: float = field(default=0.0, repr=False)

    def __post_init__(self) -> None:
        if self.min_interval is None:
            # Public (keyless) API is limited to roughly 5-15 calls/minute.
            self.min_interval = 0.5 if self.api_key else 3.0

    # -- mode helpers -----------------------------------------------------
    @property
    def base_url(self) -> str:
        return PRO_BASE_URL if self.api_key else PUBLIC_BASE_URL

    @property
    def mode(self) -> str:
        return "pro" if self.api_key else "public"

    # -- low-level request -------------------------------------------------
    def _throttle(self) -> None:
        now = time.monotonic()
        wait = self.min_interval - (now - self._last_call_at)
        if wait > 0:
            time.sleep(wait)
        self._last_call_at = time.monotonic()

    def get(self, path: str, params: Optional[dict] = None, endpoint: str = "") -> ApiResult:
        params = {k: v for k, v in (params or {}).items() if v is not None}
        query = urllib.parse.urlencode(params)
        url = f"{self.base_url}{path}" + (f"?{query}" if query else "")
        endpoint = endpoint or f"GET {path}"

        last_error: Optional[CoinGeckoError] = None
        for attempt in range(self.max_retries + 1):
            self._throttle()
            req = urllib.request.Request(url, headers=self._headers())
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    body = resp.read().decode("utf-8")
                return ApiResult(
                    data=json.loads(body),
                    endpoint=endpoint,
                    url=url,
                    retrieved_at=_utc_now(),
                )
            except urllib.error.HTTPError as exc:
                message = _extract_error_message(exc)
                last_error = CoinGeckoError(message, status=exc.code, url=url)
                if exc.code in _RETRYABLE_STATUS and attempt < self.max_retries:
                    retry_after = exc.headers.get("Retry-After") if exc.headers else None
                    delay = float(retry_after) if retry_after else self.backoff_base * (2**attempt)
                    time.sleep(delay)
                    continue
                raise last_error from exc
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                last_error = CoinGeckoError(f"Network/parse error: {exc}", url=url)
                if attempt < self.max_retries:
                    time.sleep(self.backoff_base * (2**attempt))
                    continue
                raise last_error from exc
        assert last_error is not None
        raise last_error

    def _headers(self) -> dict:
        headers = {"accept": "application/json", "User-Agent": "longtail-due-diligence-agent/0.1"}
        if self.api_key:
            headers["x-cg-pro-api-key"] = self.api_key
        return headers

    # -- Coin endpoints (work in both modes) -------------------------------
    def coin(self, coin_id: str) -> ApiResult:
        return self.get(
            f"/coins/{coin_id}",
            {
                "localization": "false",
                "tickers": "false",
                "market_data": "true",
                "community_data": "false",
                "developer_data": "false",
            },
            endpoint="GET /coins/{id}",
        )

    def coin_by_contract(self, platform_id: str, contract_address: str) -> ApiResult:
        return self.get(
            f"/coins/{platform_id}/contract/{contract_address}",
            {
                "localization": "false",
                "tickers": "false",
                "market_data": "true",
                "community_data": "false",
                "developer_data": "false",
            },
            endpoint="GET /coins/{platform_id}/contract/{contract_address}",
        )

    def market_chart(self, coin_id: str, days: int = 30, vs_currency: str = "usd") -> ApiResult:
        return self.get(
            f"/coins/{coin_id}/market_chart",
            {"vs_currency": vs_currency, "days": days},
            endpoint="GET /coins/{id}/market_chart",
        )

    def categories_list(self) -> ApiResult:
        return self.get("/coins/categories/list", endpoint="GET /coins/categories/list")

    def markets_by_category(
        self, category_id: str, vs_currency: str = "usd", per_page: int = 6
    ) -> ApiResult:
        return self.get(
            "/coins/markets",
            {
                "vs_currency": vs_currency,
                "category": category_id,
                "order": "market_cap_desc",
                "per_page": per_page,
                "page": 1,
                "price_change_percentage": "24h,30d",
            },
            endpoint="GET /coins/markets?category={category_id}",
        )

    # -- Onchain endpoints (Pro key required; 401 in public mode) ----------
    def onchain_token(self, network: str, token_address: str) -> ApiResult:
        return self.get(
            f"/onchain/networks/{network}/tokens/{token_address}",
            endpoint="GET /onchain/networks/{network}/tokens/{address}",
        )

    def onchain_token_info(self, network: str, token_address: str) -> ApiResult:
        return self.get(
            f"/onchain/networks/{network}/tokens/{token_address}/info",
            endpoint="GET /onchain/networks/{network}/tokens/{address}/info",
        )

    def onchain_token_pools(self, network: str, token_address: str) -> ApiResult:
        return self.get(
            f"/onchain/networks/{network}/tokens/{token_address}/pools",
            {"include": "base_token,quote_token,dex", "sort": "h24_volume_usd_desc"},
            endpoint="GET /onchain/networks/{network}/tokens/{address}/pools",
        )


def _extract_error_message(exc: urllib.error.HTTPError) -> str:
    try:
        body = exc.read().decode("utf-8", errors="replace")
        parsed = json.loads(body)
        status = parsed.get("status") or {}
        if status.get("error_message"):
            return f"HTTP {exc.code}: {status['error_message']}"
        if parsed.get("error"):
            return f"HTTP {exc.code}: {parsed['error']}"
        return f"HTTP {exc.code}: {body[:200]}"
    except Exception:
        return f"HTTP {exc.code}: {exc.reason}"


def _utc_now() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
