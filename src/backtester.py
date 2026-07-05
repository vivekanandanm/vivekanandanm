import pandas as pd

from src.strategy import BUY, SELL


def run_backtest(
    df: pd.DataFrame,
    initial_balance: float = 10000.0,
    position_size_pct: float = 100.0,
    fee_pct: float = 0.1,
    stop_loss_pct: "float | None" = None,
    take_profit_pct: "float | None" = None,
) -> dict:
    """Long-only backtest over a dataframe with a `signal` column (BUY/SELL/None).

    If `stop_loss_pct` / `take_profit_pct` are set, an open position exits
    early — at the stop/target price, not the candle close — the first time
    a candle's low/high crosses it, checked before that candle's SELL signal.

    Returns a dict with `trades` (closed round-trip trades), `equity_curve`,
    and summary `metrics`.
    """
    balance = initial_balance
    position = None  # {'entry_price', 'qty', 'entry_time', 'cost_basis', 'stop_price', 'target_price'}
    trades = []
    equity_rows = []

    def close_position(exit_price, exit_time, reason):
        nonlocal balance, position
        proceeds = position["qty"] * exit_price
        fee = proceeds * fee_pct / 100
        net_proceeds = proceeds - fee
        balance += net_proceeds
        pnl = net_proceeds - position["cost_basis"]
        trades.append(
            {
                "entry_time": position["entry_time"],
                "exit_time": exit_time,
                "entry_price": position["entry_price"],
                "exit_price": exit_price,
                "qty": position["qty"],
                "pnl": pnl,
                "pnl_pct": pnl / position["cost_basis"] * 100,
                "exit_reason": reason,
            }
        )
        position = None

    for _, row in df.iterrows():
        price = row["close"]

        if position is not None:
            if position["stop_price"] is not None and row["low"] <= position["stop_price"]:
                close_position(position["stop_price"], row["timestamp"], "stop_loss")
            elif position is not None and position["target_price"] is not None and row["high"] >= position["target_price"]:
                close_position(position["target_price"], row["timestamp"], "take_profit")

        equity = balance + (position["qty"] * price if position else 0.0)
        equity_rows.append({"timestamp": row["timestamp"], "equity": equity})

        signal = row.get("signal")

        if signal == BUY and position is None:
            trade_amount = balance * position_size_pct / 100
            fee = trade_amount * fee_pct / 100
            qty = (trade_amount - fee) / price
            balance -= trade_amount
            position = {
                "entry_price": price,
                "qty": qty,
                "entry_time": row["timestamp"],
                "cost_basis": trade_amount,
                "stop_price": price * (1 - stop_loss_pct / 100) if stop_loss_pct else None,
                "target_price": price * (1 + take_profit_pct / 100) if take_profit_pct else None,
            }

        elif signal == SELL and position is not None:
            close_position(price, row["timestamp"], "signal")

    equity_curve = pd.DataFrame(equity_rows)
    final_equity = equity_curve["equity"].iloc[-1] if len(equity_curve) else initial_balance

    metrics = _compute_metrics(
        trades=trades,
        equity_curve=equity_curve,
        initial_balance=initial_balance,
        final_equity=final_equity,
        df=df,
        open_position=position,
    )

    return {
        "trades": trades,
        "equity_curve": equity_curve,
        "metrics": metrics,
        "open_position": position,
    }


def _max_drawdown_pct(equity_curve: pd.DataFrame) -> float:
    if equity_curve.empty:
        return 0.0
    running_peak = equity_curve["equity"].cummax()
    drawdown = (equity_curve["equity"] - running_peak) / running_peak * 100
    return drawdown.min()


def _compute_metrics(trades, equity_curve, initial_balance, final_equity, df, open_position) -> dict:
    total_trades = len(trades)
    wins = [t for t in trades if t["pnl"] > 0]
    losses = [t for t in trades if t["pnl"] <= 0]
    win_rate = (len(wins) / total_trades * 100) if total_trades else 0.0

    first_close = df["close"].iloc[0] if len(df) else None
    last_close = df["close"].iloc[-1] if len(df) else None
    buy_and_hold_pct = (
        (last_close - first_close) / first_close * 100 if first_close else 0.0
    )

    return {
        "total_trades": total_trades,
        "wins": len(wins),
        "losses": len(losses),
        "win_rate_pct": win_rate,
        "initial_balance": initial_balance,
        "final_equity": final_equity,
        "total_return_pct": (final_equity - initial_balance) / initial_balance * 100,
        "max_drawdown_pct": _max_drawdown_pct(equity_curve),
        "buy_and_hold_return_pct": buy_and_hold_pct,
        "open_position_at_end": open_position is not None,
    }


def print_summary(result: dict) -> None:
    m = result["metrics"]
    print("=" * 50)
    print("BACKTEST SUMMARY")
    print("=" * 50)
    print(f"Total trades:         {m['total_trades']}")
    print(f"Wins / Losses:        {m['wins']} / {m['losses']}")
    print(f"Win rate:             {m['win_rate_pct']:.2f}%")
    print(f"Initial balance:      {m['initial_balance']:.2f}")
    print(f"Final equity:         {m['final_equity']:.2f}")
    print(f"Total return:         {m['total_return_pct']:.2f}%")
    print(f"Max drawdown:         {m['max_drawdown_pct']:.2f}%")
    print(f"Buy & hold return:    {m['buy_and_hold_return_pct']:.2f}%")
    reasons = {}
    for t in result["trades"]:
        reasons[t.get("exit_reason", "signal")] = reasons.get(t.get("exit_reason", "signal"), 0) + 1
    if reasons:
        print(f"Exits by reason:      {reasons}")
    if m["open_position_at_end"]:
        print("Note: a long position was still open at the end of the backtest")
        print("      (unrealized P&L is included in final equity, not in trade stats).")
    print("=" * 50)
