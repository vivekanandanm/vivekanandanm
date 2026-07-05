import csv
import json
import os
import time
from datetime import datetime, timezone

from src.data_fetcher import fetch_recent_ohlcv
from src.strategy import BUY, SELL, build_signals


def load_state(state_file: str, initial_balance: float) -> dict:
    if os.path.exists(state_file):
        with open(state_file, "r") as f:
            return json.load(f)
    return {
        "balance": initial_balance,
        "position": None,  # {'entry_price','qty','entry_time','cost_basis'}
        "last_processed_timestamp": None,
    }


def save_state(state_file: str, state: dict) -> None:
    os.makedirs(os.path.dirname(state_file), exist_ok=True)
    with open(state_file, "w") as f:
        json.dump(state, f, indent=2, default=str)


def append_trade_log(trade_log_file: str, row: dict) -> None:
    os.makedirs(os.path.dirname(trade_log_file), exist_ok=True)
    file_exists = os.path.exists(trade_log_file)
    with open(trade_log_file, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(row.keys()))
        if not file_exists:
            writer.writeheader()
        writer.writerow(row)


def check_and_trade(cfg: dict, state: dict) -> dict:
    """Fetch the latest closed candle, apply the strategy, and simulate a fill
    if a new actionable signal is present. Returns the (possibly updated) state
    plus info about what happened on this check."""
    exchange_id = cfg["exchange"]
    symbol = cfg["symbol"]
    timeframe = cfg["timeframe"]
    strat_cfg = cfg["strategy"]
    paper_cfg = cfg["paper"]

    # Fetch enough history for SMA_slow plus a small buffer, plus the
    # still-forming candle which we then discard.
    limit = strat_cfg["sma_slow"] + 5
    df = fetch_recent_ohlcv(exchange_id, symbol, timeframe, limit=limit)
    if len(df) < strat_cfg["sma_slow"] + 2:
        return {"action": "skipped", "reason": "not enough candles yet"}

    closed = df.iloc[:-1]  # drop the currently-forming candle
    signals_df = build_signals(
        closed,
        sma_fast=strat_cfg["sma_fast"],
        sma_slow=strat_cfg["sma_slow"],
        closeness_pct=strat_cfg["closeness_pct"],
        touch_tolerance_pct=strat_cfg["touch_tolerance_pct"],
    )
    latest = signals_df.iloc[-1]
    latest_ts = latest["timestamp"].isoformat()

    if state.get("last_processed_timestamp") == latest_ts:
        return {"action": "no_new_candle", "timestamp": latest_ts}

    state["last_processed_timestamp"] = latest_ts
    signal = latest["signal"]
    price = latest["close"]
    fee_pct = paper_cfg["fee_pct"]
    result = {"action": "none", "timestamp": latest_ts, "signal": signal, "price": price}

    if signal == BUY and state["position"] is None:
        trade_amount = state["balance"] * paper_cfg["position_size_pct"] / 100
        fee = trade_amount * fee_pct / 100
        qty = (trade_amount - fee) / price
        state["balance"] -= trade_amount
        state["position"] = {
            "entry_price": price,
            "qty": qty,
            "entry_time": latest_ts,
            "cost_basis": trade_amount,
        }
        result["action"] = "opened_long"
        append_trade_log(
            paper_cfg["trade_log_file"],
            {
                "timestamp": latest_ts,
                "side": "BUY",
                "price": price,
                "qty": qty,
                "balance_after": state["balance"],
            },
        )

    elif signal == SELL and state["position"] is not None:
        position = state["position"]
        proceeds = position["qty"] * price
        fee = proceeds * fee_pct / 100
        net_proceeds = proceeds - fee
        pnl = net_proceeds - position["cost_basis"]
        state["balance"] += net_proceeds
        state["position"] = None
        result["action"] = "closed_long"
        result["pnl"] = pnl
        append_trade_log(
            paper_cfg["trade_log_file"],
            {
                "timestamp": latest_ts,
                "side": "SELL",
                "price": price,
                "qty": position["qty"],
                "pnl": pnl,
                "balance_after": state["balance"],
            },
        )

    return result


def run_loop(cfg: dict, once: bool = False) -> None:
    paper_cfg = cfg["paper"]
    state = load_state(paper_cfg["state_file"], paper_cfg["initial_balance"])

    while True:
        info = check_and_trade(cfg, state)
        save_state(paper_cfg["state_file"], state)
        ts = datetime.now(timezone.utc).isoformat()
        print(f"[{ts}] {info}")

        if once:
            break
        time.sleep(paper_cfg["poll_seconds"])
