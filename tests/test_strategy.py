import pandas as pd

from src.strategy import compute_indicators, generate_cross_signals, generate_signals


def make_row(sma_fast, sma_slow, open_, high, low, close, ts="2024-01-01T00:00:00Z"):
    return {
        "timestamp": pd.Timestamp(ts),
        "open": open_,
        "high": high,
        "low": low,
        "close": close,
        "sma_fast": sma_fast,
        "sma_slow": sma_slow,
    }


def test_buy_signal_on_green_candle_touching_sma_fast_in_uptrend():
    df = pd.DataFrame(
        [make_row(sma_fast=100, sma_slow=99, open_=99.5, high=101, low=98, close=100.5)]
    )
    result = generate_signals(df, closeness_pct=2.0, touch_tolerance_pct=0.15)
    assert result["signal"].iloc[0] == "BUY"


def test_sell_signal_on_red_candle_touching_sma_fast_in_downtrend():
    df = pd.DataFrame(
        [make_row(sma_fast=100, sma_slow=101, open_=100.5, high=101.5, low=99, close=99.5)]
    )
    result = generate_signals(df, closeness_pct=2.0, touch_tolerance_pct=0.15)
    assert result["signal"].iloc[0] == "SELL"


def test_no_signal_when_smas_not_close_enough():
    # sma_fast/sma_slow differ by ~5%, filter is 2%
    df = pd.DataFrame(
        [make_row(sma_fast=105, sma_slow=100, open_=104.5, high=106, low=103, close=105.5)]
    )
    result = generate_signals(df, closeness_pct=2.0, touch_tolerance_pct=0.15)
    assert result["signal"].iloc[0] is None


def test_no_signal_when_candle_does_not_touch_sma_fast():
    df = pd.DataFrame(
        [make_row(sma_fast=100, sma_slow=99, open_=110, high=112, low=109, close=111)]
    )
    result = generate_signals(df, closeness_pct=2.0, touch_tolerance_pct=0.15)
    assert result["signal"].iloc[0] is None


def test_no_buy_signal_on_red_candle_even_in_uptrend():
    df = pd.DataFrame(
        [make_row(sma_fast=100, sma_slow=99, open_=101, high=101.5, low=98, close=99.5)]
    )
    result = generate_signals(df, closeness_pct=2.0, touch_tolerance_pct=0.15)
    assert result["signal"].iloc[0] is None


def test_cross_signal_buy_on_golden_cross():
    df = pd.DataFrame(
        [
            {"timestamp": pd.Timestamp("2024-01-01"), "sma_fast": 99, "sma_slow": 100},
            {"timestamp": pd.Timestamp("2024-01-02"), "sma_fast": 101, "sma_slow": 100},
        ]
    )
    result = generate_cross_signals(df)
    assert result["signal"].iloc[0] is None
    assert result["signal"].iloc[1] == "BUY"


def test_cross_signal_sell_on_death_cross():
    df = pd.DataFrame(
        [
            {"timestamp": pd.Timestamp("2024-01-01"), "sma_fast": 101, "sma_slow": 100},
            {"timestamp": pd.Timestamp("2024-01-02"), "sma_fast": 99, "sma_slow": 100},
        ]
    )
    result = generate_cross_signals(df)
    assert result["signal"].iloc[0] is None
    assert result["signal"].iloc[1] == "SELL"


def test_cross_signal_no_signal_without_crossing():
    df = pd.DataFrame(
        [
            {"timestamp": pd.Timestamp("2024-01-01"), "sma_fast": 101, "sma_slow": 100},
            {"timestamp": pd.Timestamp("2024-01-02"), "sma_fast": 102, "sma_slow": 100},
        ]
    )
    result = generate_cross_signals(df)
    assert result["signal"].iloc[0] is None
    assert result["signal"].iloc[1] is None


def test_compute_indicators_rolling_means():
    prices = list(range(1, 31))  # 1..30
    df = pd.DataFrame(
        {
            "timestamp": pd.date_range("2024-01-01", periods=30, freq="h"),
            "open": prices,
            "high": prices,
            "low": prices,
            "close": prices,
            "volume": [1] * 30,
        }
    )
    result = compute_indicators(df, sma_fast=5, sma_slow=10)
    # last sma_fast(5) over closes 26..30 = 28, last sma_slow(10) over 21..30 = 25.5
    assert result["sma_fast"].iloc[-1] == 28
    assert result["sma_slow"].iloc[-1] == 25.5
    assert result["sma_slow"].iloc[8] != result["sma_slow"].iloc[8]  # NaN before window fills
