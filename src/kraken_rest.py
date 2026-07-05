"""Minimal Kraken public-REST OHLCV client using `requests` directly (no ccxt).

Kraken's public OHLC endpoint only retains a limited rolling window per pair/
interval (roughly 720 candles), so this cannot pull multi-year history the
way `data_fetcher.fetch_ohlcv` (via ccxt) can against an unrestricted network.
Use it when ccxt/exchange access isn't available but plain HTTPS is.
"""

import requests

OHLC_URL = "https://api.kraken.com/0/public/OHLC"
COLUMNS = ["timestamp", "open", "high", "low", "close", "volume"]


def fetch_ohlcv(pair: str = "XBTUSD", interval_minutes: int = 60, since: "int | None" = None):
    import pandas as pd

    params = {"pair": pair, "interval": interval_minutes}
    if since is not None:
        params["since"] = since

    resp = requests.get(OHLC_URL, params=params, timeout=30)
    resp.raise_for_status()
    payload = resp.json()
    if payload.get("error"):
        raise RuntimeError(f"Kraken API error: {payload['error']}")

    result = payload["result"]
    pair_key = next(k for k in result.keys() if k != "last")
    rows = result[pair_key]

    df = pd.DataFrame(
        rows,
        columns=["time", "open", "high", "low", "close", "vwap", "volume", "count"],
    )
    df["timestamp"] = pd.to_datetime(df["time"].astype(int), unit="s", utc=True)
    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = df[col].astype(float)
    return df[COLUMNS].reset_index(drop=True)
