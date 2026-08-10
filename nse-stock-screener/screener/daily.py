"""Daily-mode screening logic."""
import logging

import pandas as pd

from . import indicators as ind

logger = logging.getLogger(__name__)

MIN_PRICE = 50
MAX_PRICE = 5000
VOLUME_SURGE_MULT = 1.5
ATR_PCT_MIN = 1.5
RSI_LOW, RSI_HIGH = 40, 70
RETURN_LOOKBACK = 5  # trading days


def screen_daily(data: dict, nifty_df: pd.DataFrame) -> pd.DataFrame:
    nifty_close = nifty_df["Close"].dropna()
    if len(nifty_close) < RETURN_LOOKBACK + 1:
        raise ValueError("Not enough Nifty 50 index history to compute 5-day return")
    nifty_5d_return = (nifty_close.iloc[-1] / nifty_close.iloc[-(RETURN_LOOKBACK + 1)] - 1) * 100

    rows = []
    for symbol, df in data.items():
        try:
            df = df.dropna(subset=["Close", "High", "Low", "Volume"])
            if len(df) < 55:
                continue  # not enough history for a stable 50 SMA

            close = df["Close"]
            high = df["High"]
            low = df["Low"]
            volume = df["Volume"]

            last_close = float(close.iloc[-1])
            if not (MIN_PRICE <= last_close <= MAX_PRICE):
                continue

            avg_vol_20 = volume.iloc[-21:-1].mean()
            yesterday_vol = volume.iloc[-1]
            if avg_vol_20 <= 0 or yesterday_vol <= VOLUME_SURGE_MULT * avg_vol_20:
                continue

            atr14 = ind.atr(high, low, close, 14).iloc[-1]
            if pd.isna(atr14) or (atr14 / last_close) * 100 <= ATR_PCT_MIN:
                continue

            sma20 = ind.sma(close, 20).iloc[-1]
            sma50 = ind.sma(close, 50).iloc[-1]
            if pd.isna(sma20) or pd.isna(sma50) or not (last_close > sma20 and last_close > sma50):
                continue

            rsi14 = ind.rsi(close, 14).iloc[-1]
            if pd.isna(rsi14) or not (RSI_LOW <= rsi14 <= RSI_HIGH):
                continue

            if len(close) < RETURN_LOOKBACK + 1:
                continue
            stock_5d_return = (close.iloc[-1] / close.iloc[-(RETURN_LOOKBACK + 1)] - 1) * 100
            if stock_5d_return <= nifty_5d_return:
                continue

            rows.append(
                {
                    "Symbol": symbol,
                    "Close": round(last_close, 2),
                    "Vol_Surge_x": round(yesterday_vol / avg_vol_20, 2),
                    "ATR_Pct": round((atr14 / last_close) * 100, 2),
                    "SMA20": round(sma20, 2),
                    "SMA50": round(sma50, 2),
                    "RSI14": round(rsi14, 1),
                    "5D_Ret_%": round(stock_5d_return, 2),
                    "Nifty_5D_Ret_%": round(nifty_5d_return, 2),
                    "Rel_Strength_%": round(stock_5d_return - nifty_5d_return, 2),
                }
            )
        except Exception as e:
            logger.debug("Skipping %s due to error: %s", symbol, e)
            continue

    result = pd.DataFrame(rows)
    if not result.empty:
        result = result.sort_values("Rel_Strength_%", ascending=False).reset_index(drop=True)
        result.index += 1
    return result
