"""CLI: python -m agent <ticker-or-solana-address> [--lang en|id] [--demo]

Live mode reads COINGECKO_API_KEY from the environment / .env.
Without a key (or with --demo) it runs on labeled fixture data.
"""
from __future__ import annotations

import argparse
import os
import sys

from .analyze import collect_fixture, collect_live
from .coingecko import CoinGeckoClient, CoinGeckoError, load_dotenv
from .memo import write_memo


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="agent",
        description="Saring — Solana token due-diligence memo with a "
                    "transparent risk score, from CoinGecko onchain data.")
    parser.add_argument("query", help="Token ticker (e.g. BONK) or Solana mint address")
    parser.add_argument("--lang", choices=["en", "id"], default="en",
                        help="Memo language (default: en)")
    parser.add_argument("--demo", action="store_true",
                        help="Run on labeled fixture data, no API key needed")
    parser.add_argument("--tier", choices=["pro", "demo"], default="pro",
                        help="CoinGecko key tier: pro = Analyst/paid (default), "
                             "demo = free Demo key")
    args = parser.parse_args(argv)

    load_dotenv()
    api_key = os.environ.get("COINGECKO_API_KEY", "").strip()
    fixture = args.demo or not api_key
    if fixture and not args.demo:
        print("No COINGECKO_API_KEY set — running in DEMO fixture mode.\n",
              file=sys.stderr)
    try:
        facts = (collect_fixture() if fixture
                 else collect_live(CoinGeckoClient(api_key, tier=args.tier),
                                   args.query))
    except CoinGeckoError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(write_memo(facts, lang=args.lang, fixture=fixture))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
