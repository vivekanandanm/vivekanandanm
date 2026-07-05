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
(default 1.5%) — i.e. the two averages need to be relatively close together.

**Touch:** a candle "touches" SMA20 if SMA20 falls within the candle's
`[low, high]` range, or the candle's `open` is within `touch_tolerance_pct`
(default 0.2%) of SMA20.

**Stop-loss:** an open position exits early if price falls `stop_loss_pct`
(default 7%) below entry, checked candle-by-candle before the SELL signal.
Without it, a single bad trade can ride a large drawdown all the way down
before the opposite signal ever fires (see Results below). Set to `null`
in `config.yaml` to disable.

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

## Results (BTC-USD, 2-year backtest via Yahoo Finance, $10,000 start)

### 1h candles

| Config | Trades | Win rate | Return | Max drawdown |
|---|---|---|---|---|
| touch, no stop-loss | 60 | 31.7% | -19.4% | -41.6% |
| touch, + 7% stop-loss | 61 | 32.8% | -1.1% | -30.1% |
| cross (golden/death), + 3% SL / 30% TP | 79 | 27.9% | +1.0% | -37.0% |
| Buy & hold over same period | — | — | +11.0% | — |

On 1h candles, both signal modes trade often and mostly underperform (or
barely match) buy-and-hold, with worse drawdowns. A fast 20/slow 200 SMA
still whipsaws a lot at this granularity.

### 4h candles (resampled from the same 1h data — `--yahoo-resample 4h`)

| Config | Trades | Win rate | Return | Max drawdown |
|---|---|---|---|---|
| touch, no stop-loss | 6 | 50.0% | +65.5% | -29.4% |
| **touch, + 5% stop-loss** | **8** | **37.5%** | **+74.4%** | **-19.2%** |
| cross, no stop-loss | 16 | 37.5% | +32.3% | -30.4% |
| Buy & hold over same period | — | — | +11.4% | — |

Slowing down to 4h candles (fewer, higher-conviction touches instead of
constant hourly noise) meaningfully beat buy-and-hold in this window,
for both signal modes.

**Caveat — read before getting excited:** the best 4h result is only 8
trades over 2 years, and roughly 60 of the 74 points of return come from
a single trade that happened to catch a ~140-day uptrend
(2024-09-17 → 2025-02-04, +60.9% on its own). That's a small sample
concentrated in one lucky-timing trade, not statistically robust evidence
of edge — a slightly different entry/exit day could have missed it
entirely. Treat all of these numbers as a demonstration of the mechanics
and a starting point for further testing (more assets, walk-forward /
out-of-sample validation, other market regimes), not a live-trading
recommendation. See the disclaimer above.

## Project layout

```
config.yaml              strategy/backtest/paper-trading parameters
src/
  config.py              loads config.yaml
  data_fetcher.py         fetches & caches OHLCV via ccxt (full history, needs exchange API access)
  kraken_rest.py          plain-REST OHLCV fetch from Kraken (no ccxt, ~30 day window)
  yahoo_finance.py        plain-REST OHLCV fetch from Yahoo Finance (no ccxt, ~2yr of 1h / full daily history)
  strategy.py             indicator + signal generation
  backtester.py           historical backtest engine + metrics (stop-loss/take-profit support)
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
python cli.py backtest --since 2023-01-01 --plot                          # ccxt / Binance, full history
python cli.py backtest --source yahoo --plot                              # Yahoo Finance, ~2yr of 1h candles
python cli.py backtest --source kraken-native --plot                      # Kraken public REST, ~30 day window
python cli.py backtest --source yahoo --signal cross --stop-loss 5        # golden/death cross signal
python cli.py backtest --source yahoo --yahoo-resample 4h --stop-loss 5   # best-performing config found so far
```

Fetches historical BTC price candles, runs the strategy, and prints a
performance summary: number of trades, win rate, total return, max
drawdown, exit reasons, and a comparison against buy-and-hold. Writes a
trade log to `logs/backtest_trades.csv` and (with `--plot`) an equity
curve chart to `logs/backtest_equity.png`.

Three data backends are available, since exchange API access (ccxt)
isn't reachable from every network:
- `ccxt` (default): full history from Binance (or any ccxt exchange), needs unrestricted exchange API access
- `yahoo`: Yahoo Finance's public chart API, no key needed, ~2 years of 1h candles for BTC-USD
- `kraken-native`: Kraken's public REST API directly (no ccxt), but only a ~30-day rolling window at 1h

`--yahoo-resample <rule>` aggregates the fetched candles up to a coarser
timeframe not offered natively by Yahoo (e.g. `4h`, `1D` — any pandas
offset alias), since Yahoo only serves 1h/1d/etc. directly.

`--signal touch` (default) or `--signal cross` selects between the
touch-SMA20 pullback strategy and the classic golden/death cross — see
Results below for how they compare.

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
