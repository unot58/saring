"""Memo writing: LLM (OpenAI-compatible) with deterministic template fallback.

The template works with only a CoinGecko key — no LLM key required.
Every number is followed by its source endpoint/field.
"""
from __future__ import annotations

import json
import math
import os

import requests

from .analyze import SRC_COIN, SRC_HOLDERS, SRC_INFO, SRC_OHLCV, SRC_PEERS, SRC_POOLS, SRC_TOKEN

STRINGS = {
    "en": {
        "title": "Saring — Solana Token Due-Diligence Memo",
        "fixture": "⚠️ DEMO MODE — fixture data, NOT real market data.",
        "snapshot": "Snapshot", "liquidity": "Liquidity", "holders": "Holders",
        "security": "Security flags", "history": "Price history (24h, hourly)",
        "peers": "Same-category peers", "risks": "Risk notes", "sources": "Sources",
        "price": "Price", "fdv": "FDV", "mcap": "Market cap",
        "reserve": "Total DEX reserve (this token, all pools)",
        "volume": "24h volume", "gt": "GT Score", "verified": "GT Verified",
        "holder_count": "Holder count", "top10": "Top-10 holder share",
        "largest": "Largest single holder", "distribution": "Holder distribution",
        "mint": "Mint authority", "freeze": "Freeze authority",
        "honeypot": "Honeypot flag", "pools": "Pools returned (page 1)",
        "top_pool": "Top pool", "pool_age": "Top pool age (days)",
        "drawdown": "Drawdown from 24h high", "liq_fdv": "Liquidity / FDV",
        "vol_liq": "24h volume / liquidity", "buy_sell": "Buy/sell tx ratio (24h)",
        "no_peers": "No CoinGecko category/peers available for this token.",
        "no_holders": "Exact top-holder list unavailable",
        "disambiguation": "Ticker disambiguation",
        "disambig_warn": "⚠️ {count} distinct Solana mints share the symbol "
                         "{symbol} in pool search. Same ticker does not mean "
                         "same token — copycats reuse popular tickers.",
        "disambig_chosen": "Selected `{mint}` — FDV {fdv}, total reserve "
                           "{reserve}, {holders} holders, GT Verified: "
                           "{verified}. Ranked by GT Verified, then "
                           "FDV/market cap, total reserve, holder count.",
        "disambig_runner": "Largest other candidate: `{mint}` — FDV {fdv}, "
                           "{holders} holders. Always verify the mint "
                           "address before trusting a ticker.",
        "yes": "yes", "no": "no", "unknown": "unknown",
        "revoked": "revoked (none)", "active": "active (yes)",
        "rest": "rest",
        "risk_score": "Transparent risk score",
        "risk_headline": "**{score} / 100 — {band}** (0 = safest, "
                         "100 = riskiest; weighted sum of the components "
                         "below, weights and thresholds in README)",
        "risk_bands": {"low": "Low", "moderate": "Moderate",
                       "high": "High", "extreme": "Extreme"},
        "risk_components": {
            "top10_concentration": "Top-10 holder concentration",
            "liquidity_to_fdv": "Liquidity / FDV",
            "honeypot": "Honeypot flag",
            "gt_score": "GT Score (inverted)",
            "mint_authority": "Mint authority",
            "freeze_authority": "Freeze authority",
            "pool_age": "Top pool age",
            "drawdown_24h": "Drawdown from 24h high",
            "gt_verified": "GT Verified",
            "volume_to_liquidity": "24h volume / liquidity",
        },
        "no_data": "no data",
        "neutral": "neutral half weight",
        "pts": "pts",
        "days_unit": "days",
        "attribution": "Data provided by CoinGecko (https://www.coingecko.com). "
                       "Not financial advice.",
    },
    "id": {
        "title": "Saring — Memo Due-Diligence Token Solana",
        "fixture": "⚠️ MODE DEMO — data fixture, BUKAN data pasar asli.",
        "snapshot": "Ringkasan", "liquidity": "Likuiditas", "holders": "Holder",
        "security": "Flag keamanan", "history": "Riwayat harga (24 jam, per jam)",
        "peers": "Pembanding sekategori", "risks": "Catatan risiko",
        "sources": "Sumber", "price": "Harga", "fdv": "FDV",
        "mcap": "Market cap",
        "reserve": "Total reserve DEX (token ini, semua pool)",
        "volume": "Volume 24 jam", "gt": "GT Score", "verified": "GT Verified",
        "holder_count": "Jumlah holder", "top10": "Porsi 10 holder teratas",
        "largest": "Holder tunggal terbesar", "distribution": "Distribusi holder",
        "mint": "Mint authority", "freeze": "Freeze authority",
        "honeypot": "Flag honeypot", "pools": "Pool yang dikembalikan (halaman 1)",
        "top_pool": "Pool teratas", "pool_age": "Umur pool teratas (hari)",
        "drawdown": "Drawdown dari high 24 jam", "liq_fdv": "Likuiditas / FDV",
        "vol_liq": "Volume 24 jam / likuiditas",
        "buy_sell": "Rasio tx beli/jual (24 jam)",
        "no_peers": "Kategori/pembanding CoinGecko tidak tersedia untuk token ini.",
        "no_holders": "Daftar top holder persis tidak tersedia",
        "disambiguation": "Disambiguasi ticker",
        "disambig_warn": "⚠️ {count} mint Solana berbeda memakai simbol "
                         "{symbol} di pencarian pool. Ticker sama bukan "
                         "berarti token sama — copycat memakai ulang ticker "
                         "populer.",
        "disambig_chosen": "Terpilih `{mint}` — FDV {fdv}, total reserve "
                           "{reserve}, {holders} holder, GT Verified: "
                           "{verified}. Ranking: GT Verified, lalu "
                           "FDV/market cap, total reserve, jumlah holder.",
        "disambig_runner": "Kandidat lain terbesar: `{mint}` — FDV {fdv}, "
                           "{holders} holder. Selalu verifikasi alamat mint "
                           "sebelum percaya ticker.",
        "yes": "ya", "no": "tidak", "unknown": "tidak diketahui",
        "revoked": "dicabut (tidak ada)", "active": "aktif (ya)",
        "rest": "sisanya",
        "risk_score": "Skor risiko transparan",
        "risk_headline": "**{score} / 100 — {band}** (0 = paling aman, "
                         "100 = paling berisiko; jumlah berbobot komponen "
                         "di bawah, bobot dan ambang di README)",
        "risk_bands": {"low": "Rendah", "moderate": "Sedang",
                       "high": "Tinggi", "extreme": "Ekstrem"},
        "risk_components": {
            "top10_concentration": "Konsentrasi 10 holder teratas",
            "liquidity_to_fdv": "Likuiditas / FDV",
            "honeypot": "Flag honeypot",
            "gt_score": "GT Score (dibalik)",
            "mint_authority": "Mint authority",
            "freeze_authority": "Freeze authority",
            "pool_age": "Umur pool teratas",
            "drawdown_24h": "Drawdown dari high 24 jam",
            "gt_verified": "GT Verified",
            "volume_to_liquidity": "Volume 24 jam / likuiditas",
        },
        "no_data": "tidak ada data",
        "neutral": "netral, setengah bobot",
        "pts": "poin",
        "days_unit": "hari",
        "attribution": "Data disediakan oleh CoinGecko (https://www.coingecko.com). "
                       "Bukan nasihat keuangan.",
    },
}


def _usd(v):
    """Money amounts (FDV, reserve, volume): cents below $1,000."""
    if v is None:
        return "n/a"
    if abs(v) >= 1000:
        return f"${v:,.0f}"
    return f"${v:,.2f}"


def _price(v):
    """Token price: enough decimals for micro-prices, never scientific."""
    if v is None:
        return "n/a"
    if abs(v) >= 1:
        return f"${v:,.2f}"
    if abs(v) >= 0.01:
        return "$" + f"{v:.4f}".rstrip("0").rstrip(".")
    if v == 0:
        return "$0.00"
    decimals = min(12, max(6, -math.floor(math.log10(abs(v))) + 2))
    text = f"{v:.{decimals}f}".rstrip("0").rstrip(".")
    return f"${text}"


def _count(v):
    return "n/a" if v is None else f"{v:,}"


def _yes_no(v, s):
    if v is None:
        return s["unknown"]
    if isinstance(v, bool):
        return s["yes"] if v else s["no"]
    text = str(v).strip().lower()
    if text in ("yes", "true"):
        return s["yes"]
    if text in ("no", "false"):
        return s["no"]
    return str(v)


def _authority(v, s):
    """Mint/freeze authority: API sends "yes"/"no"/null; null = revoked."""
    if v is None or str(v).strip().lower() in ("no", "false", "none", ""):
        return s["revoked"]
    if str(v).strip().lower() in ("yes", "true"):
        return s["active"]
    return str(v)


def _distribution(dist, s):
    if not dist:
        return "n/a"
    labels = [("top_10", "top 10"), ("11_20", "11–20"),
              ("21_40", "21–40"), ("rest", s["rest"])]
    parts = []
    for key, label in labels:
        if dist.get(key) is not None:
            try:
                parts.append(f"{label}: {float(dist[key]):.2f}%")
            except (TypeError, ValueError):
                parts.append(f"{label}: {dist[key]}")
    return ", ".join(parts) if parts else "n/a"


def _pct(v):
    return "n/a" if v is None else f"{v:.2f}%"


def _num(v):
    return "n/a" if v is None else f"{v:,.2f}"


def _risk_raw(component, s):
    raw, kind = component["raw"], component["raw_kind"]
    if component["status"] == "no_data":
        return s["no_data"]
    if raw is None and kind != "authority":  # authority null = revoked
        return s["no_data"]
    if kind == "pct":
        return _pct(raw)
    if kind == "ratio":
        return f"{_num(raw)}x"
    if kind == "days":
        return f"{raw} {s['days_unit']}"
    if kind == "authority":
        return _authority(raw, s)
    if kind == "gt_score":
        return f"{_num(raw)} / 100"
    return _yes_no(raw, s)  # yes_no / verified


def _risk_section(f, s):
    risk = f.get("risk_score")
    if not risk:
        return []
    lines = [
        f"## {s['risk_score']}",
        "- " + s["risk_headline"].format(
            score=f"{risk['score']:.1f}",
            band=s["risk_bands"][risk["band"]]),
    ]
    for c in risk["components"]:
        neutral = (f" ({s['neutral']})"
                   if c["status"] == "no_data" else "")
        lines.append(
            f"- {s['risk_components'][c['key']]}: {_risk_raw(c, s)} → "
            f"{c['points']:.1f}/{c['max_points']} {s['pts']}{neutral} "
            f"[source: {c['source']}]")
    lines.append("")
    return lines


def template_memo(f: dict, lang: str = "en", fixture: bool = False) -> str:
    s = STRINGS[lang]
    d = f["derived"]
    lines = [f"# {s['title']}: {f['name']} ({f['symbol']})", ""]
    if fixture:
        lines += [s["fixture"], ""]
    lines += [
        f"- Mint: `{f['address']}` [source: {SRC_TOKEN} -> data.attributes.address]",
        "",
    ]
    resolution = f.get("resolution")
    if resolution:
        chosen = resolution["chosen"]
        lines += [
            f"## {s['disambiguation']}",
            "- " + s["disambig_warn"].format(
                count=resolution["candidate_count"],
                symbol=chosen.get("symbol") or resolution["query"]),
            "- " + s["disambig_chosen"].format(
                mint=chosen["address"], fdv=_usd(chosen.get("fdv_usd")),
                reserve=_usd(chosen.get("total_reserve_in_usd")),
                holders=_count(chosen.get("holder_count")),
                verified=_yes_no(chosen.get("gt_verified"), s)),
        ]
        runner = resolution.get("runner_up")
        if runner:
            lines.append("- " + s["disambig_runner"].format(
                mint=runner["address"], fdv=_usd(runner.get("fdv_usd")),
                holders=_count(runner.get("holder_count"))))
        lines.append("")
    lines += _risk_section(f, s)
    lines += [
        f"## {s['snapshot']}",
        f"- {s['price']}: {_price(f['price_usd'])} [source: {SRC_TOKEN} -> price_usd]",
        f"- {s['fdv']}: {_usd(f['fdv_usd'])} [source: {SRC_TOKEN} -> fdv_usd]",
        f"- {s['mcap']}: {_usd(f['market_cap_usd'])} [source: {SRC_TOKEN} -> market_cap_usd]",
        f"- {s['gt']}: {_num(f['gt_score'])} / 100 [source: {SRC_INFO} -> gt_score]",
        f"- {s['verified']}: {_yes_no(f['gt_verified'], s)} "
        f"[source: {SRC_INFO} -> gt_verified]",
        "",
        f"## {s['liquidity']}",
        f"- {s['reserve']}: {_usd(f['total_reserve_in_usd'])} "
        f"[source: {SRC_TOKEN} -> total_reserve_in_usd]",
        f"- {s['volume']}: {_usd(f['volume_h24_usd'])} "
        f"[source: {SRC_TOKEN} -> volume_usd.h24]",
        f"- {s['liq_fdv']}: {_pct(d.get('liquidity_to_fdv_pct'))} "
        f"[derived: total_reserve_in_usd / fdv_usd]",
        f"- {s['vol_liq']}: {_num(d.get('volume_to_liquidity_24h'))}x "
        f"[derived: volume_usd.h24 / total_reserve_in_usd]",
        f"- {s['pools']}: {f['pool_count']} [source: {SRC_POOLS} -> data[]]",
        f"- {s['top_pool']}: {f['top_pool']['name']} "
        f"({f['top_pool']['dex'] or 'DEX n/a'}), reserve "
        f"{_usd(f['top_pool']['reserve_in_usd'])} "
        f"[source: {SRC_POOLS} -> data[0].attributes]",
        f"- {s['pool_age']}: {d.get('top_pool_age_days', 'n/a')} "
        f"[derived from {SRC_POOLS} -> pool_created_at]",
        f"- {s['buy_sell']}: {_num(d.get('buy_sell_tx_ratio_24h'))} "
        f"[derived from {SRC_POOLS} -> transactions.h24]",
        "",
        f"## {s['holders']}",
        f"- {s['holder_count']}: {_count(f['holder_count'])} "
        f"[source: {SRC_INFO} -> holders.count]",
        f"- {s['distribution']}: {_distribution(f['holder_distribution'], s)} "
        f"[source: {SRC_INFO} -> holders.distribution_percentage]",
    ]
    if f["top_holders"]:
        lines += [
            f"- {s['top10']}: {_pct(d.get('top10_holder_pct'))} "
            f"[derived: sum of {SRC_HOLDERS} -> holders[].percentage]",
            f"- {s['largest']}: {_pct(d.get('largest_holder_pct'))} "
            f"[source: {SRC_HOLDERS} -> holders[0].percentage]",
        ]
    else:
        lines.append(f"- {s['no_holders']}"
                     + (f" ({f['holder_note']})" if f.get("holder_note") else ""))
    lines += [
        "",
        f"## {s['security']}",
        f"- {s['mint']}: {_authority(f['mint_authority'], s)} "
        f"[source: {SRC_INFO} -> mint_authority]",
        f"- {s['freeze']}: {_authority(f['freeze_authority'], s)} "
        f"[source: {SRC_INFO} -> freeze_authority]",
        f"- {s['honeypot']}: {_yes_no(f['is_honeypot'], s)} "
        f"[source: {SRC_INFO} -> is_honeypot]",
        "",
        f"## {s['history']}",
        f"- {s['drawdown']}: {_pct(d.get('drawdown_from_24h_high_pct'))} "
        f"[derived from {SRC_OHLCV} -> ohlcv_list[]]",
        f"- {s['volume']} (OHLCV sum): {_usd(d.get('ohlcv_volume_24h_usd'))} "
        f"[derived from {SRC_OHLCV} -> ohlcv_list[].volume]",
        "",
        f"## {s['peers']}",
    ]
    if f["peers"]:
        lines.append(f"Category: {f['peer_category']} "
                     f"[source: {SRC_COIN} -> categories]")
        for p in f["peers"][:5]:
            lines.append(
                f"- {p.get('name')} ({str(p.get('symbol', '')).upper()}): "
                f"mcap {_usd(p.get('market_cap'))}, 24h "
                f"{_pct(p.get('price_change_percentage_24h'))} "
                f"[source: {SRC_PEERS} -> market_cap, price_change_percentage_24h]")
    else:
        lines.append(f"- {s['no_peers']}")
    lines += ["", f"## {s['risks']}"]
    risks = _risk_notes(f, lang)
    lines += [f"- {r}" for r in risks] or ["- —"]
    lines += ["", f"## {s['sources']}"]
    lines += [f"- {k}: {v}" for k, v in f["sources"].items()]
    lines += ["", s["attribution"]]
    return "\n".join(lines)


def _risk_notes(f: dict, lang: str) -> list[str]:
    d, notes = f["derived"], []
    idn = lang == "id"
    if str(f["mint_authority"]).lower() == "yes":
        notes.append("Mint authority masih aktif — supply bisa ditambah."
                     if idn else "Mint authority is still active — supply can grow.")
    if str(f["freeze_authority"]).lower() == "yes":
        notes.append("Freeze authority masih aktif — wallet bisa dibekukan."
                     if idn else "Freeze authority is still active — wallets can be frozen.")
    if str(f["is_honeypot"]).lower() == "yes":
        notes.append("Flag honeypot = yes." if idn else "Honeypot flag = yes.")
    if (d.get("top10_holder_pct") or 0) >= 40:
        notes.append(f"Top-10 holder {_pct(d['top10_holder_pct'])} — konsentrasi tinggi."
                     if idn else
                     f"Top-10 holders control {_pct(d['top10_holder_pct'])} — high concentration.")
    if (d.get("liquidity_to_fdv_pct") or 100) < 5:
        notes.append(f"Likuiditas/FDV hanya {_pct(d['liquidity_to_fdv_pct'])} — slippage besar."
                     if idn else
                     f"Liquidity/FDV is only {_pct(d['liquidity_to_fdv_pct'])} — expect heavy slippage.")
    if (d.get("top_pool_age_days") or 999) < 7:
        notes.append("Pool teratas berumur < 7 hari." if idn
                     else "Top pool is under 7 days old.")
    if not f["gt_verified"]:
        notes.append("Belum GT Verified — metadata belum terverifikasi."
                     if idn else "Not GT Verified — metadata is unvetted.")
    return notes


def llm_memo(f: dict, lang: str = "en", fixture: bool = False) -> str | None:
    """OpenAI-compatible chat completion; None if unconfigured/failed."""
    base = os.environ.get("LLM_BASE_URL", "").rstrip("/")
    key = os.environ.get("LLM_API_KEY", "")
    model = os.environ.get("LLM_MODEL", "")
    if not (base and key and model):
        return None
    language = "Indonesian" if lang == "id" else "English"
    system = (
        "You write short Solana token due-diligence memos. Use ONLY the numbers "
        "in the provided JSON facts; never invent figures. After every number, "
        "cite its source endpoint/field from facts.sources in brackets. "
        "If facts.resolution is present, open with its copycat warning: "
        "several mints share the ticker, state which mint was selected and "
        "the numbers behind the choice. "
        "Always present facts.risk_score: the composite score out of 100, "
        "its band, and every component with its raw value, points and "
        "max_points exactly as given; components with status no_data must "
        "be called out as no data scoring the neutral half weight. Never "
        "recompute, adjust or invent score numbers. "
        f"Write in {language}. Title the memo 'Saring'. End with CoinGecko attribution and a "
        "not-financial-advice note."
        + (" The data is FIXTURE/demo data — say so prominently." if fixture else "")
    )
    try:
        resp = requests.post(
            f"{base}/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={"model": model, "temperature": 0.2, "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": json.dumps(f, default=str)},
            ]},
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]
    except Exception:
        return None


def write_memo(f: dict, lang: str = "en", fixture: bool = False) -> str:
    return llm_memo(f, lang, fixture) or template_memo(f, lang, fixture)
