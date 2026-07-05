# Crypto Trading Bot — SMA20/SMA200 Touch Strategy

A Python bot that backtests and paper-trades a moving-average strategy on
crypto pairs via [CCXT](https://github.com/ccxt/ccxt). **No real orders are
ever placed by this code** — it only backtests historical data and
simulates ("paper trades") live data. There is no live-execution path.

> **Disclaimer:** This is not financial advice. Trading crypto is risky.
> Backtested performance does not guarantee future results. Only connect
> real exchange API keys and real funds after you've thoroughly validated
> the strategy yourself, and even then, trade at your own risk.

## Strategy

On each closed candle, compute:

- `SMA20` — 20-period simple moving average of close price
- `SMA200` — 200-period simple moving average of close price
- `closeness = |SMA20 - SMA200| / SMA200 * 100`

**Filter:** signals are only considered when `closeness <= closeness_pct`
(default 2%) — i.e. the two averages need to be relatively close together.

**Touch:** a candle "touches" SMA20 if SMA20 falls within the candle's
`[low, high]` range, or the candle's `open` is within `touch_tolerance_pct`
(default 0.15%) of SMA20.

**BUY (enter long)** when all of:
- `SMA20 > SMA200` (short-term average above long-term — uptrend)
- closeness filter passes
- the candle is green (`close > open`)
- the candle touches SMA20

**SELL (exit long)** when all of:
- `SMA20 < SMA200` (downtrend)
- closeness filter passes
- the candle is red (`close < open`)
- the candle touches SMA20

This is a **long-only spot strategy**: BUY opens a long position if flat,
SELL closes an open long position. There is no short-selling. A SELL
signal while flat, or a BUY signal while already long, is ignored.

## Project layout

```
config.yaml              strategy/backtest/paper-trading parameters
src/
  config.py              loads config.yaml
  data_fetcher.py         fetches & caches OHLCV via ccxt
  strategy.py             indicator + signal generation
  backtester.py           historical backtest engine + metrics
  paper_trader.py         live paper-trading loop (simulated orders only)
cli.py                    command-line entrypoint
tests/
  test_strategy.py        unit tests for signal logic
data/                     cached OHLCV CSVs
logs/                     paper-trading state, trade logs, backtest outputs
```

## Setup

```bash
pip install -r requirements.txt
```

## Usage

### Backtest against historical data

```bash
python cli.py backtest --since 2023-01-01 --plot
```

Fetches historical BTC/USDT 1h candles from Binance (public data, no API
key required), runs the strategy, and prints a performance summary:
number of trades, win rate, total return, max drawdown, and a comparison
against buy-and-hold. Writes a trade log to `logs/backtest_trades.csv` and
(with `--plot`) an equity curve chart to `logs/backtest_equity.png`.

### Paper trade live

```bash
python cli.py paper
```

Polls Binance for the latest closed candle, applies the same signal
logic, and simulates order fills — logging each simulated trade to
`logs/paper_trades.csv` and persisting balance/position state to
`logs/paper_state.json` so it survives restarts. **No real orders are
sent**; this only reads public market data.

## Configuration

Edit `config.yaml` to change the symbol, timeframe, SMA periods,
closeness/touch thresholds, starting balance, position sizing, or fee
assumptions.
