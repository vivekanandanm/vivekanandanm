"""Resolves the stock universe (Nifty 500 symbols) to scan.

Priority order:
  1. An explicit --universe-file supplied by the user.
  2. A fresh local cache of the official NSE list (< 30 days old).
  3. A live download from the NSE archives.
  4. A bundled fallback sample list (data/nifty500_fallback.csv), used only
     if the live download fails (e.g. no internet, NSE blocking the request).

The bundled fallback is a curated sample of well-known NSE large/mid-cap
symbols, NOT a guaranteed-complete or up-to-date Nifty 500 list. For
accurate, current constituents, let the live download succeed, or pass
--universe-file pointing at a fresh copy of the official NSE CSV
(https://archives.nseindia.com/content/indices/ind_nifty500list.csv).
"""
import logging
import os
import time
from io import StringIO

import pandas as pd
import requests

logger = logging.getLogger(__name__)

NSE_NIFTY500_URL = "https://archives.nseindia.com/content/indices/ind_nifty500list.csv"
_BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_PATH = os.path.join(_BASE_DIR, "data", "nifty500_cache.csv")
FALLBACK_PATH = os.path.join(_BASE_DIR, "data", "nifty500_fallback.csv")
CACHE_MAX_AGE_DAYS = 30

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Accept": "text/csv,application/vnd.ms-excel,*/*",
}


def _symbols_from_df(df: pd.DataFrame, col_hint: str = "Symbol") -> list:
    col = col_hint if col_hint in df.columns else df.columns[0]
    return [s.strip() for s in df[col].dropna().astype(str).tolist() if s.strip()]


def _download_from_nse() -> list:
    session = requests.Session()
    # NSE requires a prior visit to the site to pick up cookies before the CSV endpoint will respond.
    session.get("https://www.nseindia.com", headers=_HEADERS, timeout=10)
    resp = session.get(NSE_NIFTY500_URL, headers=_HEADERS, timeout=15)
    resp.raise_for_status()
    df = pd.read_csv(StringIO(resp.text))
    symbols = _symbols_from_df(df)
    if not symbols:
        raise ValueError("NSE download returned no symbols")
    return symbols


def get_nifty500_symbols(universe_file: str = None, refresh: bool = False) -> list:
    """Returns a list of bare NSE ticker symbols (no .NS suffix)."""
    if universe_file:
        df = pd.read_csv(universe_file)
        symbols = _symbols_from_df(df)
        logger.info("Loaded %d symbols from %s", len(symbols), universe_file)
        return symbols

    if not refresh and os.path.exists(CACHE_PATH):
        age_days = (time.time() - os.path.getmtime(CACHE_PATH)) / 86400
        if age_days < CACHE_MAX_AGE_DAYS:
            symbols = _symbols_from_df(pd.read_csv(CACHE_PATH))
            logger.info("Loaded %d symbols from cache (%.1f days old)", len(symbols), age_days)
            return symbols

    try:
        symbols = _download_from_nse()
        os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
        pd.DataFrame({"Symbol": symbols}).to_csv(CACHE_PATH, index=False)
        logger.info("Downloaded %d symbols from NSE and cached to %s", len(symbols), CACHE_PATH)
        return symbols
    except Exception as e:
        logger.warning(
            "Live NSE universe download failed (%s). Falling back to bundled sample list "
            "(not a complete/current Nifty 500). Pass --universe-file for an accurate list.",
            e,
        )
        symbols = _symbols_from_df(pd.read_csv(FALLBACK_PATH))
        logger.info("Loaded %d symbols from bundled fallback list", len(symbols))
        return symbols
