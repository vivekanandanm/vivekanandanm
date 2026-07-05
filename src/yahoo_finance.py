"""Historical OHLCV client for Yahoo Finance's public chart API (no API key).

Used as a data backend when exchange APIs aren't reachable. Yahoo retains
~2 years of 1h candles and full daily history for BTC-USD, far deeper than
Kraken's public OHLC REST endpoint (~30 days).
"""

import requests

CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
COLUMNS = ["timestamp", "open", "high", "low", "close", "volume"]

# Yahoo rejects requests without a browser-like User-Agent.
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}


def fetch_ohlcv(symbol: str = "BTC-USD", interval: str = "1h", range_: str = "730d"):
    """Fetch OHLCV candles for `symbol` at `interval` (e.g. '1h', '1d') over
    the given `range_` (e.g. '730d', 'max'). Returns a DataFrame sorted by
    timestamp with any incomplete/null rows dropped."""
    import pandas as pd

    resp = requests.get(
        CHART_URL.format(symbol=symbol),
        params={"range": range_, "interval": interval},
        headers=HEADERS,
        timeout=30,
    )
    resp.raise_for_status()
    payload = resp.json()

    if payload["chart"].get("error"):
        raise RuntimeError(f"Yahoo Finance API error: {payload['chart']['error']}")

    result = payload["chart"]["result"][0]
    timestamps = result["timestamp"]
    quote = result["indicators"]["quote"][0]

    df = pd.DataFrame(
        {
            "timestamp": pd.to_datetime(timestamps, unit="s", utc=True),
            "open": quote["open"],
            "high": quote["high"],
            "low": quote["low"],
            "close": quote["close"],
            "volume": quote["volume"],
        }
    )
    df = df.dropna(subset=["open", "high", "low", "close"])
    return df[COLUMNS].sort_values("timestamp").reset_index(drop=True)


def resample(df, rule: str):
    """Aggregate finer candles (e.g. 1h) up to a coarser timeframe (e.g. '4h',
    '1D') Yahoo doesn't offer natively. `rule` is a pandas offset alias."""
    resampled = (
        df.set_index("timestamp")
        .resample(rule, label="left", closed="left")
        .agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
        .dropna()
        .reset_index()
    )
    return resampled[COLUMNS]
