import argparse
import os

import pandas as pd

from src.backtester import print_summary, run_backtest
from src.config import load_config
from src.data_fetcher import load_or_fetch
from src.kraken_rest import fetch_ohlcv as fetch_kraken_native
from src.paper_trader import run_loop
from src.strategy import build_signals
from src.yahoo_finance import fetch_ohlcv as fetch_yahoo
from src.yahoo_finance import resample as resample_yahoo


def cmd_backtest(args) -> None:
    cfg = load_config()
    strat_cfg = cfg["strategy"]
    bt_cfg = cfg["backtest"]
    since = args.since or bt_cfg["since"]

    if args.source == "yahoo":
        print(f"Fetching BTC-USD {args.yahoo_interval} candles from Yahoo Finance (range={args.yahoo_range})...")
        df = fetch_yahoo("BTC-USD", interval=args.yahoo_interval, range_=args.yahoo_range)
        if args.yahoo_resample:
            df = resample_yahoo(df, args.yahoo_resample)
            print(f"Resampled to {args.yahoo_resample} candles.")
    elif args.source == "kraken-native":
        print("Fetching BTC/USD 1h candles from Kraken's public REST API (no ccxt)...")
        print("Note: Kraken's OHLC endpoint only returns a recent rolling window (~30 days for 1h).")
        df = fetch_kraken_native("XBTUSD", interval_minutes=60)
    else:
        print(f"Fetching {cfg['symbol']} {cfg['timeframe']} candles from {cfg['exchange']} since {since}...")
        df = load_or_fetch(
            exchange_id=cfg["exchange"],
            symbol=cfg["symbol"],
            timeframe=cfg["timeframe"],
            since=since,
            cache_path=bt_cfg["data_file"],
            refresh=args.refresh,
        )
    print(f"Loaded {len(df)} candles.")

    signals_df = build_signals(
        df,
        sma_fast=strat_cfg["sma_fast"],
        sma_slow=strat_cfg["sma_slow"],
        closeness_pct=strat_cfg["closeness_pct"],
        touch_tolerance_pct=strat_cfg["touch_tolerance_pct"],
        mode=args.signal,
    )

    result = run_backtest(
        signals_df,
        initial_balance=bt_cfg["initial_balance"],
        position_size_pct=bt_cfg["position_size_pct"],
        fee_pct=bt_cfg["fee_pct"],
        stop_loss_pct=args.stop_loss if args.stop_loss is not None else bt_cfg.get("stop_loss_pct"),
        take_profit_pct=args.take_profit if args.take_profit is not None else bt_cfg.get("take_profit_pct"),
    )
    print_summary(result)

    trades_path = "logs/backtest_trades.csv"
    os.makedirs("logs", exist_ok=True)
    pd.DataFrame(result["trades"]).to_csv(trades_path, index=False)
    print(f"Trade log written to {trades_path}")

    if args.plot:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        equity = result["equity_curve"]
        plt.figure(figsize=(12, 5))
        plt.plot(equity["timestamp"], equity["equity"])
        plt.title(f"Equity curve — {cfg['symbol']} {cfg['timeframe']} SMA20/SMA200 strategy")
        plt.xlabel("Time")
        plt.ylabel("Equity")
        plt.tight_layout()
        plot_path = "logs/backtest_equity.png"
        plt.savefig(plot_path)
        print(f"Equity curve chart written to {plot_path}")


def cmd_paper(args) -> None:
    cfg = load_config()
    run_loop(cfg, once=args.once)


def main() -> None:
    parser = argparse.ArgumentParser(description="Crypto trading bot (SMA20/SMA200 touch strategy)")
    subparsers = parser.add_subparsers(dest="command", required=True)

    backtest_parser = subparsers.add_parser("backtest", help="Backtest against historical data")
    backtest_parser.add_argument("--since", help="Override start date, e.g. 2023-01-01")
    backtest_parser.add_argument("--refresh", action="store_true", help="Refetch all historical data, ignoring cache")
    backtest_parser.add_argument("--plot", action="store_true", help="Save an equity curve chart")
    backtest_parser.add_argument(
        "--source",
        choices=["ccxt", "kraken-native", "yahoo"],
        default="ccxt",
        help="Data backend: ccxt (full history, needs exchange API access), kraken-native (plain REST, ~30 day window), or yahoo (plain REST, ~2yr of 1h / full daily history)",
    )
    backtest_parser.add_argument("--yahoo-interval", default="1h", help="Yahoo Finance interval, e.g. 1h, 1d (default: 1h)")
    backtest_parser.add_argument("--yahoo-range", default="730d", help="Yahoo Finance lookback range, e.g. 730d, max (default: 730d)")
    backtest_parser.add_argument(
        "--yahoo-resample",
        default=None,
        help="Aggregate fetched Yahoo candles up to a coarser timeframe not offered natively, e.g. 4h, 1D (pandas offset alias)",
    )
    backtest_parser.add_argument(
        "--signal",
        choices=["touch", "cross"],
        default="touch",
        help="Signal mode: touch (SMA20/SMA200 closeness + candle-touches-SMA20 pullback entry) or cross (classic golden/death cross)",
    )
    backtest_parser.add_argument("--stop-loss", type=float, default=None, help="Override stop-loss %% below entry (default: config.yaml value)")
    backtest_parser.add_argument("--take-profit", type=float, default=None, help="Override take-profit %% above entry (default: config.yaml value)")
    backtest_parser.set_defaults(func=cmd_backtest)

    paper_parser = subparsers.add_parser("paper", help="Run the live paper-trading loop (simulated orders only)")
    paper_parser.add_argument("--once", action="store_true", help="Check a single time and exit, instead of looping")
    paper_parser.set_defaults(func=cmd_paper)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
