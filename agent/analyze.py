"""Collect due-diligence facts for one Solana token.

Every fact carries a `source` string naming the exact CoinGecko endpoint
and field it came from, so the memo can cite each number.
"""
from __future__ import annotations

from datetime import datetime, timezone

from . import fixtures
from .coingecko import ADDRESS_RE, CoinGeckoClient, CoinGeckoError

SRC_SEARCH = "GET /onchain/search/pools"
SRC_TOKEN = "GET /onchain/networks/solana/tokens/{address}"
SRC_INFO = "GET /onchain/networks/solana/tokens/{address}/info"
SRC_POOLS = "GET /onchain/networks/solana/tokens/{token_address}/pools"
SRC_HOLDERS = "GET /onchain/networks/solana/tokens/{address}/top_holders"
SRC_OHLCV = "GET /onchain/networks/solana/pools/{pool_address}/ohlcv/hour"
SRC_COIN = "GET /coins/{id}"
SRC_PEERS = "GET /coins/markets?category={category_id}"


def _f(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


MAX_CANDIDATES = 8  # symbol-matching mints verified with token-level data


def _normalize_symbol(symbol):
    """Uppercase and drop a leading $ (many Solana symbols are like $WIF)."""
    return (symbol or "").strip().lstrip("$").strip().upper()


def _candidate_mints(result, query):
    """Distinct mints whose symbol matches the query exactly.

    Both sides of each searched pool are considered: the real token often
    appears as the quote token in its own deepest pools. Candidates are
    pre-ranked by their best pool reserve only to choose which ones get
    verified; pool reserve never decides the winner, because it counts
    both sides of a pool and lets a copycat paired with a valuable quote
    token outrank the real token.
    """
    included = {i["id"]: i.get("attributes", {}) for i in result.get("included", [])}
    by_mint = {}
    for pool in result.get("data", []):
        reserve = _f(pool.get("attributes", {}).get("reserve_in_usd")) or 0.0
        rels = pool.get("relationships", {})
        for side in ("base_token", "quote_token"):
            rel = (rels.get(side, {}).get("data", {}) or {})
            attrs = included.get(rel.get("id"), {})
            address = attrs.get("address")
            if not address:
                continue
            if _normalize_symbol(attrs.get("symbol")) != _normalize_symbol(query):
                continue
            entry = by_mint.setdefault(address, {
                "address": address, "name": attrs.get("name"),
                "symbol": attrs.get("symbol"), "best_pool_reserve": 0.0})
            entry["best_pool_reserve"] = max(entry["best_pool_reserve"], reserve)
    return sorted(by_mint.values(),
                  key=lambda c: c["best_pool_reserve"], reverse=True)


def _verify_candidate(client, cand):
    """Attach token-level metrics used for ranking; None if fetch fails."""
    try:
        token_data = client.token_data(cand["address"])
        info = client.token_info(cand["address"])
    except CoinGeckoError:
        return None
    t = token_data["data"]["attributes"]
    i = info["data"]["attributes"]
    checked = dict(cand)
    checked.update({
        "name": t.get("name") or cand.get("name"),
        "fdv_usd": _f(t.get("fdv_usd")),
        "market_cap_usd": _f(t.get("market_cap_usd")),
        "total_reserve_in_usd": _f(t.get("total_reserve_in_usd")),
        "holder_count": (i.get("holders") or {}).get("count"),
        "gt_verified": bool(i.get("gt_verified")),
        "_token_data": token_data, "_info": info,
    })
    return checked


def _rank_key(cand):
    size = max(cand.get("fdv_usd") or 0.0, cand.get("market_cap_usd") or 0.0)
    return (1 if cand.get("gt_verified") else 0, size,
            cand.get("total_reserve_in_usd") or 0.0,
            cand.get("holder_count") or 0)


def _public_candidate(cand):
    return {k: cand.get(k) for k in
            ("address", "name", "symbol", "fdv_usd", "market_cap_usd",
             "total_reserve_in_usd", "holder_count", "gt_verified")}


def _fallback_mint(result, query):
    """Name search (no exact symbol match): base token of deepest pool."""
    included = {i["id"]: i.get("attributes", {}) for i in result.get("included", [])}
    best, best_reserve = None, -1.0
    for pool in result.get("data", []):
        rel = (pool.get("relationships", {}).get("base_token", {})
               .get("data", {}) or {})
        attrs = included.get(rel.get("id"), {})
        reserve = _f(pool.get("attributes", {}).get("reserve_in_usd")) or 0.0
        if attrs.get("address") and reserve > best_reserve:
            best, best_reserve = attrs["address"], reserve
    if not best:
        raise CoinGeckoError(f"No Solana pool found for '{query}' via {SRC_SEARCH}")
    return best


def resolve_token(client: CoinGeckoClient, query: str):
    """Ticker/name -> (mint, resolution, token_data, info).

    Address input passes through untouched (resolution/data/info None).
    Ticker input collects every distinct mint sharing the exact symbol,
    verifies the top candidates with token-level data, and ranks by
    GT Verified, then FDV/market cap, total reserve, holder count.
    `resolution` is set only when more than one mint shares the symbol,
    so the memo can warn about copycats. The chosen candidate's already
    fetched token_data/info are returned for reuse.
    """
    if ADDRESS_RE.match(query):
        return query, None, None, None
    result = client.search_pools(query)
    candidates = _candidate_mints(result, query)
    if not candidates:
        return _fallback_mint(result, query), None, None, None
    verified = []
    for cand in candidates[:MAX_CANDIDATES]:
        checked = _verify_candidate(client, cand)
        if checked:
            verified.append(checked)
    if not verified:
        raise CoinGeckoError(
            f"Found {len(candidates)} mint(s) with symbol '{query}' via "
            f"{SRC_SEARCH} but token data could not be fetched for any")
    verified.sort(key=_rank_key, reverse=True)
    chosen = verified[0]
    resolution = None
    if len(candidates) > 1:
        resolution = {
            "query": query,
            "candidate_count": len(candidates),
            "verified_count": len(verified),
            "chosen": _public_candidate(chosen),
            "runner_up": (_public_candidate(verified[1])
                          if len(verified) > 1 else None),
        }
    return (chosen["address"], resolution,
            chosen["_token_data"], chosen["_info"])


def _facts(token_data, info, pools, holders, ohlcv, peers, peer_category,
           holder_note=None, resolution=None):
    t = token_data["data"]["attributes"]
    i = info["data"]["attributes"]
    pool_list = pools.get("data", [])
    top_pool = pool_list[0]["attributes"] if pool_list else {}
    dex_names = {x["id"]: x.get("attributes", {}).get("name")
                 for x in pools.get("included", []) if x.get("type") == "dex"}
    facts = {
        "name": t.get("name"), "symbol": t.get("symbol"),
        "address": t.get("address"), "coingecko_coin_id": t.get("coingecko_coin_id"),
        "price_usd": _f(t.get("price_usd")), "fdv_usd": _f(t.get("fdv_usd")),
        "market_cap_usd": _f(t.get("market_cap_usd")),
        "total_reserve_in_usd": _f(t.get("total_reserve_in_usd")),
        "volume_h24_usd": _f((t.get("volume_usd") or {}).get("h24")),
        "gt_score": i.get("gt_score"), "gt_score_details": i.get("gt_score_details"),
        "gt_verified": i.get("gt_verified"),
        "holder_count": (i.get("holders") or {}).get("count"),
        "holder_distribution": (i.get("holders") or {}).get("distribution_percentage"),
        "mint_authority": i.get("mint_authority"),
        "freeze_authority": i.get("freeze_authority"),
        "is_honeypot": i.get("is_honeypot"),
        "pool_count": len(pool_list),
        "top_pool": {
            "address": top_pool.get("address"), "name": top_pool.get("name"),
            "reserve_in_usd": _f(top_pool.get("reserve_in_usd")),
            "volume_h24_usd": _f((top_pool.get("volume_usd") or {}).get("h24")),
            "price_change_h24_pct": _f((top_pool.get("price_change_percentage") or {}).get("h24")),
            "tx_h24": (top_pool.get("transactions") or {}).get("h24"),
            "pool_created_at": top_pool.get("pool_created_at"),
            "dex": dex_names.get(
                (pool_list[0].get("relationships", {}).get("dex", {})
                 .get("data", {}) or {}).get("id")) if pool_list else None,
        },
        "top_holders": None, "holder_note": holder_note,
        "resolution": resolution,
        "ohlcv_hour_24": [], "peers": peers, "peer_category": peer_category,
        "sources": {
            "price/fdv/reserve/volume": f"{SRC_TOKEN} -> data.attributes",
            "gt_score/holders/security": f"{SRC_INFO} -> data.attributes",
            "pools": f"{SRC_POOLS} -> data[].attributes",
            "top_holders": f"{SRC_HOLDERS} -> data.attributes.holders[]",
            "ohlcv": f"{SRC_OHLCV} -> data.attributes.ohlcv_list[]",
            "peers": f"{SRC_PEERS} (category from {SRC_COIN} -> categories)",
        },
    }
    if resolution:
        facts["sources"]["resolution"] = (
            f"{SRC_SEARCH} (symbol-matching mints) ranked by {SRC_INFO} "
            f"-> gt_verified, {SRC_TOKEN} -> fdv_usd/market_cap_usd/"
            f"total_reserve_in_usd, {SRC_INFO} -> holders.count")
    if holders:
        hs = holders["data"]["attributes"].get("holders", [])
        facts["top_holders"] = [
            {"rank": h.get("rank"), "address": h.get("address"),
             "label": h.get("label"), "percentage": _f(h.get("percentage"))}
            for h in hs
        ]
    if ohlcv:
        candles = ohlcv["data"]["attributes"].get("ohlcv_list", [])
        facts["ohlcv_hour_24"] = [
            {"timestamp": c[0], "open": c[1], "high": c[2], "low": c[3],
             "close": c[4], "volume": c[5]} for c in candles
        ]
    facts["derived"] = _derived(facts)
    facts["risk_score"] = _risk_score(facts)
    facts["sources"]["risk_score"] = (
        "derived locally by Saring from the components below; weights and "
        "thresholds documented in README 'Transparent risk score'")
    return facts


def _derived(f):
    d = {}
    if f["total_reserve_in_usd"] and f["fdv_usd"]:
        d["liquidity_to_fdv_pct"] = 100 * f["total_reserve_in_usd"] / f["fdv_usd"]
    if f["volume_h24_usd"] and f["total_reserve_in_usd"]:
        d["volume_to_liquidity_24h"] = f["volume_h24_usd"] / f["total_reserve_in_usd"]
    if f["top_holders"]:
        pcts = [h["percentage"] or 0 for h in f["top_holders"]]
        d["top10_holder_pct"] = sum(pcts[:10])
        d["largest_holder_pct"] = max(pcts) if pcts else None
    candles = f["ohlcv_hour_24"]
    if candles:
        high = max(c["high"] for c in candles)
        last_close = max(candles, key=lambda c: c["timestamp"])["close"]
        if high:
            d["drawdown_from_24h_high_pct"] = 100 * (last_close - high) / high
        d["ohlcv_volume_24h_usd"] = sum(c["volume"] for c in candles)
    created = f["top_pool"].get("pool_created_at")
    if created:
        try:
            dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
            d["top_pool_age_days"] = (datetime.now(timezone.utc) - dt).days
        except ValueError:
            pass
    tx = f["top_pool"].get("tx_h24") or {}
    if tx.get("sells"):
        d["buy_sell_tx_ratio_24h"] = (tx.get("buys") or 0) / tx["sells"]
    return d


# --- Transparent composite risk score (0 = safest, 100 = riskiest) ---
# Weights sum to 100. Every component uses only data already collected
# above, shows its raw value + points + source in the memo, and is
# documented with thresholds in README ("Transparent risk score") so
# anyone can recompute the score by hand. Missing data scores the
# neutral half of the component weight and is labeled "no data" —
# never invented, never silently zero.
RISK_WEIGHTS = {
    "top10_concentration": 22,
    "liquidity_to_fdv": 18,
    "honeypot": 12,
    "gt_score": 10,
    "mint_authority": 8,
    "freeze_authority": 8,
    "pool_age": 6,
    "drawdown_24h": 6,
    "gt_verified": 5,
    "volume_to_liquidity": 5,
}


def _band_fraction(value, bands):
    """bands: [(min_value, fraction_of_weight), ...] checked high to low."""
    for threshold, fraction in bands:
        if value >= threshold:
            return fraction
    return bands[-1][1]


def _yes_no_fraction(value):
    """yes -> full weight, no -> zero, anything else -> None (no data)."""
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    text = str(value).strip().lower() if value is not None else ""
    if text in ("yes", "true"):
        return 1.0
    if text in ("no", "false"):
        return 0.0
    return None


def _authority_fraction(value):
    """Authority fields: "yes" = active; "no"/null = revoked (API shape)."""
    if value is None:
        return 0.0
    return _yes_no_fraction(value)


def _risk_score(f):
    d = f["derived"]
    components = []

    def add(key, raw, raw_kind, fraction, source):
        weight = RISK_WEIGHTS[key]
        no_data = fraction is None
        points = round(weight * (0.5 if no_data else fraction), 1)
        components.append({
            "key": key, "raw": raw, "raw_kind": raw_kind,
            "points": points, "max_points": weight,
            "status": "no_data" if no_data else "scored",
            "source": source,
        })

    top10 = d.get("top10_holder_pct")
    top10_source = f"derived: sum of {SRC_HOLDERS} -> holders[].percentage"
    if top10 is None:  # top_holders unavailable: holder distribution fallback
        dist = (f.get("holder_distribution") or {}).get("top_10")
        top10 = _f(dist)
        top10_source = f"{SRC_INFO} -> holders.distribution_percentage.top_10"
    add("top10_concentration", top10, "pct",
        None if top10 is None else _band_fraction(top10, [
            (70, 1.0), (50, 0.85), (35, 0.65), (20, 0.45), (10, 0.2),
            (float("-inf"), 0.0)]),
        top10_source)

    liq = d.get("liquidity_to_fdv_pct")
    add("liquidity_to_fdv", liq, "pct",
        None if liq is None else _band_fraction(liq, [
            (20, 0.0), (10, 0.15), (5, 0.35), (2, 0.55), (0.5, 0.75),
            (float("-inf"), 1.0)]),
        "derived: total_reserve_in_usd / fdv_usd")

    add("honeypot", f.get("is_honeypot"), "yes_no",
        _yes_no_fraction(f.get("is_honeypot")),
        f"{SRC_INFO} -> is_honeypot")

    gt = _f(f.get("gt_score"))
    add("gt_score", gt, "gt_score",
        None if gt is None else max(0.0, min(1.0, (100.0 - gt) / 100.0)),
        f"{SRC_INFO} -> gt_score")

    add("mint_authority", f.get("mint_authority"), "authority",
        _authority_fraction(f.get("mint_authority")),
        f"{SRC_INFO} -> mint_authority")
    add("freeze_authority", f.get("freeze_authority"), "authority",
        _authority_fraction(f.get("freeze_authority")),
        f"{SRC_INFO} -> freeze_authority")

    age = d.get("top_pool_age_days")
    add("pool_age", age, "days",
        None if age is None else _band_fraction(age, [
            (180, 0.0), (90, 0.25), (30, 0.5), (7, 0.75),
            (float("-inf"), 1.0)]),
        f"derived from {SRC_POOLS} -> pool_created_at")

    drawdown = d.get("drawdown_from_24h_high_pct")
    add("drawdown_24h", drawdown, "pct",
        None if drawdown is None else _band_fraction(drawdown, [
            (-2, 0.0), (-5, 0.25), (-10, 0.5), (-20, 0.75),
            (float("-inf"), 1.0)]),
        f"derived from {SRC_OHLCV} -> ohlcv_list[]")

    verified = f.get("gt_verified")
    add("gt_verified", verified, "verified",
        None if verified is None else (0.0 if verified else 1.0),
        f"{SRC_INFO} -> gt_verified")

    vol_liq = d.get("volume_to_liquidity_24h")
    if vol_liq is None:
        vol_fraction = None
    elif vol_liq < 0.01:
        vol_fraction = 1.0    # near-dead market
    elif vol_liq < 0.05:
        vol_fraction = 0.6
    elif vol_liq <= 3:
        vol_fraction = 0.0    # healthy turnover band
    elif vol_liq <= 10:
        vol_fraction = 0.4
    else:
        vol_fraction = 0.75   # extreme churn / possible wash volume
    add("volume_to_liquidity", vol_liq, "ratio", vol_fraction,
        "derived: volume_usd.h24 / total_reserve_in_usd")

    score = round(sum(c["points"] for c in components), 1)
    band = ("low" if score < 25 else "moderate" if score < 50
            else "high" if score < 75 else "extreme")
    return {
        "score": score, "max": 100, "band": band,
        "components": components,
        "no_data_count": sum(1 for c in components
                             if c["status"] == "no_data"),
        "method": "weighted sum of the components below; missing data "
                  "scores the neutral half of its weight and is labeled "
                  "no data; weights/thresholds in README",
    }


def collect_live(client: CoinGeckoClient, query: str) -> dict:
    mint, resolution, token_data, info = resolve_token(client, query)
    if token_data is None:  # address input or name-search fallback
        token_data = client.token_data(mint)
        info = client.token_info(mint)
    pools = client.top_pools(mint)
    holders, holder_note = None, None
    try:
        holders = client.top_holders(mint, holders=10)
    except CoinGeckoError as exc:  # Analyst+ only; degrade gracefully
        holder_note = f"top_holders unavailable ({exc})"
    ohlcv = None
    if pools.get("data"):
        pool_addr = pools["data"][0]["attributes"]["address"]
        try:
            ohlcv = client.pool_ohlcv_hour(pool_addr, mint, limit=24)
        except CoinGeckoError:
            ohlcv = None
    peers, peer_category = [], None
    coin_id = token_data["data"]["attributes"].get("coingecko_coin_id")
    if coin_id:
        try:
            names = [c for c in client.coin_categories(coin_id)
                     if not c.endswith("Ecosystem")]
            ids = client.category_ids()
            for name in names:
                if name in ids:
                    peer_category = name
                    peers = client.category_markets(ids[name], per_page=10)
                    break
        except CoinGeckoError:
            peers, peer_category = [], None
    return _facts(token_data, info, pools, holders, ohlcv, peers, peer_category,
                  holder_note, resolution=resolution)


def collect_fixture() -> dict:
    """Demo facts from labeled fixture data (not real market data)."""
    return _facts(fixtures.TOKEN_DATA, fixtures.TOKEN_INFO, fixtures.TOP_POOLS,
                  fixtures.TOP_HOLDERS, fixtures.OHLCV, fixtures.PEERS,
                  fixtures.PEER_CATEGORY, resolution=fixtures.RESOLUTION)
