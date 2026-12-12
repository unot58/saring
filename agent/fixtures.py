"""FIXTURE data for --demo mode. NOT real market data.

Shapes mirror the documented CoinGecko response schemas
(docs.coingecko.com reference pages for token data / token info /
top pools / top holders / pool OHLCV / coins markets), filled with
invented numbers for a fictional token so the full pipeline can run
end-to-end without an API key.
"""

MINT = "FIXTUREmint1111111111111111111111111111111"
POOL = "FIXTUREpool1111111111111111111111111111111"

SEARCH = {
    "data": [{
        "id": f"solana_{POOL}", "type": "pool",
        "attributes": {"address": POOL, "name": "FIXT / SOL",
                       "reserve_in_usd": "412300.55"},
        "relationships": {
            "base_token": {"data": {"id": f"solana_{MINT}", "type": "token"}},
            "quote_token": {"data": {"id": "solana_So11111111111111111111111111111111111111112", "type": "token"}},
            "dex": {"data": {"id": "raydium", "type": "dex"}},
        },
    }],
    "included": [{
        "id": f"solana_{MINT}", "type": "token",
        "attributes": {"address": MINT, "name": "Fixture Token (demo data)",
                       "symbol": "FIXT", "decimals": 6, "coingecko_coin_id": None},
    }],
}

TOKEN_DATA = {
    "data": {
        "id": f"solana_{MINT}", "type": "token",
        "attributes": {
            "address": MINT, "name": "Fixture Token (demo data)", "symbol": "FIXT",
            "decimals": 6, "coingecko_coin_id": None,
            "total_supply": "1000000000000000.0",
            "normalized_total_supply": "1000000000.0",
            "price_usd": "0.004210", "fdv_usd": "4210000.00",
            "total_reserve_in_usd": "398450.20",
            "volume_usd": {"h24": "187650.40"},
            "market_cap_usd": None,
        },
        "relationships": {"top_pools": {"data": [{"id": f"solana_{POOL}", "type": "pool"}]}},
    },
    "included": [],
}

TOKEN_INFO = {
    "data": {
        "id": f"solana_{MINT}", "type": "token",
        "attributes": {
            "address": MINT, "name": "Fixture Token (demo data)", "symbol": "FIXT",
            "decimals": 6, "coingecko_coin_id": None,
            "gt_score": 61.4,
            "gt_score_details": {"pool": 58.0, "transaction": 64.0,
                                 "creation": 70.0, "info": 55.0, "holders": 60.0},
            "gt_verified": False,
            "holders": {
                "count": 8421,
                "distribution_percentage": {"top_10": "28.40", "11_20": "9.10",
                                            "21_40": "8.30", "rest": "54.20"},
                "last_updated": "2026-12-12T00:00:00Z",
            },
            "mint_authority": "no", "freeze_authority": "no",
            "is_honeypot": "no", "is_nsfw": False,
            "developer_address": "FIXTUREdev11111111111111111111111111111111",
        },
    }
}

TOP_POOLS = {
    "data": [{
        "id": f"solana_{POOL}", "type": "pool",
        "attributes": {
            "address": POOL, "name": "FIXT / SOL",
            "pool_created_at": "2026-11-02T10:00:00Z",
            "base_token_price_usd": "0.004210", "fdv_usd": "4210000.00",
            "market_cap_usd": None,
            "price_change_percentage": {"m5": "0.10", "m15": "0.40", "m30": "0.90",
                                        "h1": "1.80", "h6": "-3.20", "h24": "-8.40"},
            "transactions": {"h24": {"buys": 812, "sells": 905,
                                     "buyers": 540, "sellers": 611}},
            "volume_usd": {"h24": "187650.40"},
            "reserve_in_usd": "412300.55",
        },
        "relationships": {
            "base_token": {"data": {"id": f"solana_{MINT}", "type": "token"}},
            "quote_token": {"data": {"id": "solana_So11111111111111111111111111111111111111112", "type": "token"}},
            "dex": {"data": {"id": "raydium", "type": "dex"}},
        },
    }],
    "included": [{"id": "raydium", "type": "dex",
                  "attributes": {"name": "Raydium"}}],
}

TOP_HOLDERS = {
    "data": {
        "id": f"solana_{MINT}", "type": "top_holder",
        "attributes": {
            "last_updated_at": "2026-12-12T00:00:00Z",
            # percentages sum to 28.40, matching distribution top_10 above
            "holders": [
                {"rank": i + 1, "address": f"FIXTUREholder{i+1:02d}111111111111111111111111",
                 "label": None, "amount": str(int(p * 10_000_000)),
                 "percentage": f"{p:.2f}", "value": "19366.00"}
                for i, p in enumerate(
                    [4.6, 4.1, 3.7, 3.3, 2.9, 2.5, 2.2, 1.9, 1.6, 1.6])
            ],
        },
    }
}

# [timestamp, open, high, low, close, volume] — hourly, oldest last in API;
# kept newest-first here to mirror the documented example ordering.
OHLCV = {
    "data": {"id": f"solana_{POOL}", "type": "ohlcv",
             "attributes": {"ohlcv_list": [
                 [1765497600 - i * 3600, 0.0046 - i * 0.00001, 0.0048 - i * 0.00001,
                  0.0041 - i * 0.00001, 0.00421 - i * 0.000005, 7800.0 + i * 120]
                 for i in range(24)
             ]}},
    "meta": {"base": {"name": "Fixture Token (demo data)", "symbol": "FIXT",
                      "coingecko_coin_id": None, "address": MINT},
             "quote": {"name": "Wrapped SOL", "symbol": "SOL",
                       "coingecko_coin_id": "solana",
                       "address": "So11111111111111111111111111111111111111112"}},
}

PEERS = [
    {"id": "fixture-peer-a", "symbol": "fpa", "name": "Fixture Peer A",
     "current_price": 0.0123, "market_cap": 12500000, "total_volume": 640000,
     "price_change_percentage_24h": 2.4},
    {"id": "fixture-peer-b", "symbol": "fpb", "name": "Fixture Peer B",
     "current_price": 0.00087, "market_cap": 3100000, "total_volume": 98000,
     "price_change_percentage_24h": -5.1},
]
PEER_CATEGORY = "Fixture Category (demo data)"

# Ticker disambiguation example: 3 fictional mints share the FIXT symbol;
# the chosen one matches TOKEN_DATA/TOKEN_INFO above, the runner-up is a
# fictional copycat. All numbers invented, like the rest of this file.
RESOLUTION = {
    "query": "FIXT",
    "candidate_count": 3,
    "verified_count": 3,
    "chosen": {"address": MINT, "name": "Fixture Token (demo data)",
               "symbol": "FIXT", "fdv_usd": 4210000.0, "market_cap_usd": None,
               "total_reserve_in_usd": 398450.20, "holder_count": 8421,
               "gt_verified": False},
    "runner_up": {"address": "FIXTUREcopycat111111111111111111111111111",
                  "name": "Fixture Token (demo data)", "symbol": "FIXT",
                  "fdv_usd": 128000.0, "market_cap_usd": None,
                  "total_reserve_in_usd": 420.0, "holder_count": 37,
                  "gt_verified": False},
}
