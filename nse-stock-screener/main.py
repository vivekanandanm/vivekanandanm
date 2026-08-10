#!/usr/bin/env python3
"""NSE (Nifty 500) stock screener - CLI entry point.

Usage:
    python main.py                          # daily mode
    python main.py --weekly                 # weekly mode
    python main.py --gapcheck                # gap-check the latest saved shortlist
    python main.py --gapcheck output/foo.csv  # gap-check a specific shortlist
"""
import argparse
import logging
import os
import sys
from datetime import datetime

from tabulate import tabulate

from screener.daily import screen_daily
from screener.data_fetch import fetch_history, fetch_index
from screener.gapcheck import run_gapcheck
from screener.universe import get_nifty500_symbols
from screener.weekly import screen_weekly

OUTPUT_DIR = "output"

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("screener")


def _save_csv(df, prefix: str) -> str:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    path = os.path.join(OUTPUT_DIR, f"{prefix}_{stamp}.csv")
    df.to_csv(path, index_label="Rank")
    return path


def _print_table(df, title: str):
    print(f"\n=== {title} ({len(df)} matches) ===\n")
    if df.empty:
        print("No stocks matched the screening criteria.")
        return
    print(tabulate(df, headers="keys", tablefmt="psql"))


def _parse_args():
    parser = argparse.ArgumentParser(description="NSE Nifty 500 stock screener")
    parser.add_argument("--weekly", action="store_true", help="Run the weekly-timeframe screen instead of daily")
    parser.add_argument(
        "--gapcheck",
        nargs="?",
        const=True,
        default=False,
        metavar="SHORTLIST_CSV",
        help="Re-filter a saved shortlist CSV by opening gap (-3%% to +5%%). "
        "Optionally pass a path; defaults to the most recently saved shortlist in output/.",
    )
    parser.add_argument("--universe-file", help="CSV with a 'Symbol' column to scan instead of the Nifty 500 list")
    parser.add_argument("--refresh-universe", action="store_true", help="Force re-download of the Nifty 500 list")
    parser.add_argument("--limit", type=int, help="Limit the number of symbols scanned (useful for quick testing)")
    return parser.parse_args()


def main():
    args = _parse_args()

    if args.gapcheck:
        shortlist_path = args.gapcheck if isinstance(args.gapcheck, str) else None
        try:
            result, used_path = run_gapcheck(shortlist_path)
        except (FileNotFoundError, ValueError) as e:
            logger.error(str(e))
            sys.exit(1)
        logger.info("Gap-checking shortlist: %s", used_path)
        _print_table(result, "Gap Check (-3% to +5%)")
        if not result.empty:
            out_path = _save_csv(result, "gapcheck")
            logger.info("Saved to %s", out_path)
        return

    symbols = get_nifty500_symbols(universe_file=args.universe_file, refresh=args.refresh_universe)
    if args.limit:
        symbols = symbols[: args.limit]
    logger.info("Universe size: %d symbols", len(symbols))

    if args.weekly:
        data = fetch_history(symbols, period="5y", interval="1d")
        logger.info("Fetched usable data for %d/%d symbols", len(data), len(symbols))
        result = screen_weekly(data)
        _print_table(result, "Weekly Screen: 20SMA>200SMA, Volume Surge, RSI 45-65")
        prefix = "weekly_shortlist"
    else:
        data = fetch_history(symbols, period="1y", interval="1d")
        logger.info("Fetched usable data for %d/%d symbols", len(data), len(symbols))
        try:
            nifty_df = fetch_index("^NSEI", period="3mo", interval="1d")
        except Exception as e:
            logger.error("Failed to fetch Nifty 50 index data: %s", e)
            sys.exit(1)
        result = screen_daily(data, nifty_df)
        _print_table(result, "Daily Screen: Volume Surge + Trend + RSI + Relative Strength")
        prefix = "daily_shortlist"

    if not result.empty:
        out_path = _save_csv(result, prefix)
        logger.info("Saved shortlist to %s", out_path)


if __name__ == "__main__":
    main()
