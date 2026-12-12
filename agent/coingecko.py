"""Plain-REST CoinGecko client (no SDK, no MCP, no agent skill).

Base URL / auth header depend on key tier, per CoinGecko docs:
- Analyst (paid) key: https://pro-api.coingecko.com/api/v3 + x-cg-pro-api-key
- Demo (free) key:    https://api.coingecko.com/api/v3     + x-cg-demo-api-key
Docs: https://docs.coingecko.com/docs/data-delivery-methods.md
"""
from __future__ import annotations

import os
import re
from pathlib import Path

import requests

NETWORK = "solana"
TIERS = {
    "pro": ("https://pro-api.coingecko.com/api/v3", "x-cg-pro-api-key"),
    "demo": ("https://api.coingecko.com/api/v3", "x-cg-demo-api-key"),
}
# Solana mint addresses are base58 (no 0, O, I, l), typically 32-44 chars.
ADDRESS_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")


def load_dotenv(path: Path | None = None) -> None:
    """Minimal .env loader (KEY=VALUE lines); existing env vars win."""
    path = path or Path.cwd() / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip("'\""))


class CoinGeckoError(RuntimeError):
    pass


class CoinGeckoClient:
    def __init__(self, api_key: str, tier: str = "pro", timeout: int = 30):
        if tier not in TIERS:
            raise ValueError(f"tier must be one of {sorted(TIERS)}")
        self.base_url, header = TIERS[tier]
        # Optional override (e.g. a local proxy or mock server for testing).
        self.base_url = os.environ.get("COINGECKO_BASE_URL", self.base_url).rstrip("/")
        self.tier = tier
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({header: api_key, "accept": "application/json"})

    def get(self, path: str, params: dict | None = None):
        resp = self.session.get(
            f"{self.base_url}{path}", params=params or {}, timeout=self.timeout
        )
        if resp.status_code != 200:
            raise CoinGeckoError(
                f"GET {path} -> HTTP {resp.status_code}: {resp.text[:300]}"
            )
        return resp.json()

    # --- endpoint wrappers (paths verified against docs.coingecko.com) ---
    def search_pools(self, query: str):
        """GET /onchain/search/pools — resolve ticker/name/address to pools."""
        return self.get(
            "/onchain/search/pools",
            {"query": query, "network": NETWORK,
             "include": "base_token,quote_token,dex", "page": 1},
        )

    def token_data(self, address: str):
        """GET /onchain/networks/{network}/tokens/{address}?include=top_pools"""
        return self.get(
            f"/onchain/networks/{NETWORK}/tokens/{address}",
            {"include": "top_pools"},
        )

    def token_info(self, address: str):
        """GET .../tokens/{address}/info — GT score, holders, security flags."""
        return self.get(f"/onchain/networks/{NETWORK}/tokens/{address}/info")

    def top_pools(self, address: str):
        """GET .../tokens/{token_address}/pools — pools ranked by liquidity/volume."""
        return self.get(
            f"/onchain/networks/{NETWORK}/tokens/{address}/pools",
            {"include": "dex", "page": 1},
        )

    def top_holders(self, address: str, holders: int = 10):
        """GET .../tokens/{address}/top_holders — Analyst plan and above only."""
        return self.get(
            f"/onchain/networks/{NETWORK}/tokens/{address}/top_holders",
            {"holders": holders},
        )

    def pool_ohlcv_hour(self, pool_address: str, token_address: str, limit: int = 24):
        """GET .../pools/{pool_address}/ohlcv/hour — hourly candles, USD."""
        return self.get(
            f"/onchain/networks/{NETWORK}/pools/{pool_address}/ohlcv/hour",
            {"aggregate": 1, "limit": limit, "currency": "usd",
             "token": token_address},
        )

    def coin_categories(self, coin_id: str) -> list[str]:
        """GET /coins/{id} — category names for peer comparison."""
        data = self.get(
            f"/coins/{coin_id}",
            {"localization": "false", "tickers": "false", "market_data": "false",
             "community_data": "false", "developer_data": "false"},
        )
        return data.get("categories") or []

    def category_ids(self) -> dict[str, str]:
        """GET /coins/categories/list — map category name -> category_id."""
        return {c["name"]: c["category_id"] for c in self.get("/coins/categories/list")}

    def category_markets(self, category_id: str, per_page: int = 10):
        """GET /coins/markets?category=... — same-category peers by market cap."""
        return self.get(
            "/coins/markets",
            {"vs_currency": "usd", "category": category_id,
             "order": "market_cap_desc", "per_page": per_page, "page": 1,
             "price_change_percentage": "24h"},
        )
