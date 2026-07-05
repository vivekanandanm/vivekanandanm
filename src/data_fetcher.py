import os
import time
from datetime import datetime, timezone

import ccxt
import pandas as pd

COLUMNS = ["timestamp", "open", "high", "low", "close", "volume"]


def _make_exchange(exchange_id: str):
    exchange_class = getattr(ccxt, exchange_id)
    return exchange_class({"enableRateLimit": True})


def _normalize_iso8601(value: str) -> str:
    """Accept plain dates like '2024-06-01' as well as full ISO8601 timestamps."""
    if len(value) <= len("YYYY-MM-DD"):
        return value + "T00:00:00Z"
    return value


def fetch_ohlcv(
    exchange_id: str,
    symbol: str,
    timeframe: str,
    since: str,
    until: "str | None" = None,
) -> pd.DataFrame:
    """Fetch OHLCV candles from `since` up to `until` (default: now), paginating
    past the exchange's per-request candle limit."""
    exchange = _make_exchange(exchange_id)
    since_ms = exchange.parse8601(_normalize_iso8601(since)) if isinstance(since, str) else since
    until_ms = (
        exchange.parse8601(_normalize_iso8601(until)) if isinstance(until, str) else until
    ) or exchange.milliseconds()

    all_candles = []
    cursor = since_ms
    limit = 1000

    while cursor < until_ms:
        batch = exchange.fetch_ohlcv(symbol, timeframe=timeframe, since=cursor, limit=limit)
        if not batch:
            break
        all_candles.extend(batch)
        last_ts = batch[-1][0]
        next_cursor = last_ts + exchange.parse_timeframe(timeframe) * 1000
        if next_cursor <= cursor:
            break
        cursor = next_cursor
        if len(batch) < limit:
            break
        time.sleep(exchange.rateLimit / 1000)

    df = pd.DataFrame(all_candles, columns=COLUMNS)
    df = df[df["timestamp"] <= until_ms]
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
    df = df.drop_duplicates(subset="timestamp").sort_values("timestamp").reset_index(drop=True)
    return df


def fetch_recent_ohlcv(exchange_id: str, symbol: str, timeframe: str, limit: int) -> pd.DataFrame:
    """Fetch the most recent `limit` candles (used by the live paper trader)."""
    exchange = _make_exchange(exchange_id)
    batch = exchange.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
    df = pd.DataFrame(batch, columns=COLUMNS)
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
    return df.sort_values("timestamp").reset_index(drop=True)


def load_or_fetch(
    exchange_id: str,
    symbol: str,
    timeframe: str,
    since: str,
    cache_path: str,
    refresh: bool = False,
) -> pd.DataFrame:
    """Load cached OHLCV from `cache_path` if present, fetching only the missing
    tail from the exchange. Pass refresh=True to ignore the cache and refetch."""
    if not refresh and os.path.exists(cache_path):
        cached = pd.read_csv(cache_path, parse_dates=["timestamp"])
        if cached["timestamp"].dt.tz is None:
            cached["timestamp"] = cached["timestamp"].dt.tz_localize("UTC")
        last_ts = cached["timestamp"].max()
        fetch_since = last_ts.isoformat()
        fresh = fetch_ohlcv(exchange_id, symbol, timeframe, since=fetch_since)
        combined = (
            pd.concat([cached, fresh], ignore_index=True)
            .drop_duplicates(subset="timestamp")
            .sort_values("timestamp")
            .reset_index(drop=True)
        )
    else:
        combined = fetch_ohlcv(exchange_id, symbol, timeframe, since=since)

    os.makedirs(os.path.dirname(cache_path), exist_ok=True)
    combined.to_csv(cache_path, index=False)
    return combined
