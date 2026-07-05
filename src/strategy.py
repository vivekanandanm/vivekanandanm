import pandas as pd

BUY = "BUY"
SELL = "SELL"


def compute_indicators(df: pd.DataFrame, sma_fast: int, sma_slow: int) -> pd.DataFrame:
    df = df.copy()
    df["sma_fast"] = df["close"].rolling(sma_fast).mean()
    df["sma_slow"] = df["close"].rolling(sma_slow).mean()
    return df


def _touches_sma_fast(row, touch_tolerance_pct: float) -> bool:
    sma_fast = row["sma_fast"]
    if row["low"] <= sma_fast <= row["high"]:
        return True
    return abs(row["open"] - sma_fast) / sma_fast * 100 <= touch_tolerance_pct


def generate_signals(
    df: pd.DataFrame,
    sma_fast: int = 20,
    sma_slow: int = 200,
    closeness_pct: float = 2.0,
    touch_tolerance_pct: float = 0.15,
) -> pd.DataFrame:
    """Add a `signal` column (BUY / SELL / None) to df per the SMA20/SMA200
    touch strategy described in README.md. Requires `sma_fast`/`sma_slow`
    columns produced by compute_indicators()."""
    df = df.copy()
    signals = [None] * len(df)

    for i, row in df.iterrows():
        if pd.isna(row["sma_fast"]) or pd.isna(row["sma_slow"]):
            continue

        closeness = abs(row["sma_fast"] - row["sma_slow"]) / row["sma_slow"] * 100
        if closeness > closeness_pct:
            continue

        if not _touches_sma_fast(row, touch_tolerance_pct):
            continue

        is_green = row["close"] > row["open"]
        is_red = row["close"] < row["open"]

        if row["sma_fast"] > row["sma_slow"] and is_green:
            signals[i] = BUY
        elif row["sma_fast"] < row["sma_slow"] and is_red:
            signals[i] = SELL

    df["signal"] = signals
    return df


def build_signals(
    df: pd.DataFrame,
    sma_fast: int = 20,
    sma_slow: int = 200,
    closeness_pct: float = 2.0,
    touch_tolerance_pct: float = 0.15,
) -> pd.DataFrame:
    df = compute_indicators(df, sma_fast, sma_slow)
    return generate_signals(df, sma_fast, sma_slow, closeness_pct, touch_tolerance_pct)
