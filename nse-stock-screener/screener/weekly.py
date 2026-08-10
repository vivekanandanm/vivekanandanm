"""Weekly-mode screening logic."""
import logging

import pandas as pd

from . import indicators as ind

logger = logging.getLogger(__name__)

RSI_LOW, RSI_HIGH = 45, 65
_WEEKLY_AGG = {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}


def _to_weekly(df: pd.DataFrame) -> pd.DataFrame:
    weekly = df.resample("W-FRI").agg(_WEEKLY_AGG)
    return weekly.dropna(subset=["Close"])


def screen_weekly(data: dict) -> pd.DataFrame:
    rows = []
    for symbol, df in data.items():
        try:
            df = df.dropna(subset=["Close", "High", "Low", "Volume"])
            weekly = _to_weekly(df)
            if len(weekly) < 205:
                continue  # need ~200 weeks + buffer for a stable 200 SMA

            close = weekly["Close"]
            volume = weekly["Volume"]

            sma20 = ind.sma(close, 20).iloc[-1]
            sma200 = ind.sma(close, 200).iloc[-1]
            if pd.isna(sma20) or pd.isna(sma200) or not (sma20 > sma200):
                continue

            avg_vol_20w = volume.iloc[-21:-1].mean()
            last_vol = volume.iloc[-1]
            if avg_vol_20w <= 0 or last_vol <= avg_vol_20w:
                continue

            rsi14 = ind.rsi(close, 14).iloc[-1]
            if pd.isna(rsi14) or not (RSI_LOW <= rsi14 <= RSI_HIGH):
                continue

            rows.append(
                {
                    "Symbol": symbol,
                    "Close": round(float(close.iloc[-1]), 2),
                    "Weekly_SMA20": round(sma20, 2),
                    "Weekly_SMA200": round(sma200, 2),
                    "Vol_Surge_x": round(last_vol / avg_vol_20w, 2),
                    "Weekly_RSI14": round(rsi14, 1),
                }
            )
        except Exception as e:
            logger.debug("Skipping %s due to error: %s", symbol, e)
            continue

    result = pd.DataFrame(rows)
    if not result.empty:
        result = result.sort_values("Vol_Surge_x", ascending=False).reset_index(drop=True)
        result.index += 1
    return result
