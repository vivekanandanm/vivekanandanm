"""Gap-check mode: re-filters a saved shortlist CSV by opening gap %.

Intended to run around 9:20 AM IST, shortly after the market open, to weed
out shortlisted stocks that gapped too far up or down overnight.
"""
import glob
import logging
import os

import pandas as pd
import yfinance as yf

logger = logging.getLogger(__name__)

OUTPUT_DIR = "output"
GAP_LOW_PCT = -3.0
GAP_HIGH_PCT = 5.0


def _find_latest_shortlist() -> str:
    files = [f for f in glob.glob(os.path.join(OUTPUT_DIR, "*.csv")) if not os.path.basename(f).startswith("gapcheck_")]
    if not files:
        raise FileNotFoundError(
            f"No saved shortlist CSV found in {OUTPUT_DIR}/. Run daily or --weekly mode first."
        )
    return max(files, key=os.path.getmtime)


def run_gapcheck(shortlist_path: str = None, low_pct: float = GAP_LOW_PCT, high_pct: float = GAP_HIGH_PCT):
    path = shortlist_path or _find_latest_shortlist()
    if not os.path.exists(path):
        raise FileNotFoundError(f"Shortlist file not found: {path}")

    shortlist = pd.read_csv(path)
    if "Symbol" not in shortlist.columns:
        raise ValueError(f"'{path}' has no 'Symbol' column; not a valid shortlist file")

    rows = []
    for symbol in shortlist["Symbol"]:
        ticker = f"{symbol}.NS"
        try:
            df = yf.download(ticker, period="5d", interval="1d", progress=False, auto_adjust=False)
            df = df.dropna(subset=["Open", "Close"])
            if len(df) < 2:
                logger.warning("Not enough recent data for %s, skipping", symbol)
                continue
            prev_close = float(df["Close"].iloc[-2])
            today_open = float(df["Open"].iloc[-1])
            if prev_close <= 0:
                continue
            gap_pct = (today_open - prev_close) / prev_close * 100
            if low_pct <= gap_pct <= high_pct:
                rows.append(
                    {
                        "Symbol": symbol,
                        "Prev_Close": round(prev_close, 2),
                        "Today_Open": round(today_open, 2),
                        "Gap_%": round(gap_pct, 2),
                    }
                )
        except Exception as e:
            logger.warning("Gap check failed for %s: %s", symbol, e)
            continue

    result = pd.DataFrame(rows)
    if not result.empty:
        result = result.sort_values("Gap_%", ascending=False).reset_index(drop=True)
        result.index += 1
    return result, path
