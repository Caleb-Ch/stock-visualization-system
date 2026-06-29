from __future__ import annotations

import math

import numpy as np
import pandas as pd


def ma_cross_signals(df: pd.DataFrame, fast_col: str = "MA5", slow_col: str = "MA20") -> pd.DataFrame:
    out = df.copy()
    if fast_col not in out.columns or slow_col not in out.columns:
        raise ValueError(f"Missing moving average columns: {fast_col}, {slow_col}")
    out["signal"] = 0
    cross_up = (out[fast_col] > out[slow_col]) & (out[fast_col].shift(1) <= out[slow_col].shift(1))
    cross_down = (out[fast_col] < out[slow_col]) & (out[fast_col].shift(1) >= out[slow_col].shift(1))
    out.loc[cross_up, "signal"] = 1
    out.loc[cross_down, "signal"] = -1
    return out


def run_simple_backtest(df: pd.DataFrame, signal_col: str = "signal") -> tuple[pd.DataFrame, dict]:
    out = df.copy()
    out["position"] = 0
    position = 0
    entry_price = None
    trades: list[float] = []

    for i in range(len(out)):
        sig = int(out.iloc[i][signal_col]) if signal_col in out.columns else 0
        price = float(out.iloc[i]["close"])
        if sig == 1 and position == 0:
            position = 1
            entry_price = price
        elif sig == -1 and position == 1:
            position = 0
            if entry_price:
                trades.append((price - entry_price) / entry_price)
            entry_price = None
        out.at[out.index[i], "position"] = position

    out["ret"] = out["close"].pct_change().fillna(0.0)
    out["strategy_ret"] = out["position"].shift(1).fillna(0) * out["ret"]
    out["equity"] = (1 + out["strategy_ret"]).cumprod()

    if len(out) > 1:
        total_return = float(out["equity"].iloc[-1] - 1)
        years = len(out) / 252
        annual_return = float((out["equity"].iloc[-1] ** (1 / years) - 1) if years > 0 else 0.0)
    else:
        total_return = 0.0
        annual_return = 0.0

    cummax = out["equity"].cummax()
    drawdown = out["equity"] / cummax - 1
    max_drawdown = float(drawdown.min()) if not drawdown.empty else 0.0

    win_rate = float(np.mean([1 if t > 0 else 0 for t in trades])) if trades else 0.0

    metrics = {
        "total_return": total_return,
        "annual_return": annual_return,
        "max_drawdown": max_drawdown,
        "win_rate": win_rate,
        "trade_count": len(trades),
    }
    return out, metrics


def format_metrics(metrics: dict) -> dict:
    return {
        "Total Return": f"{metrics.get('total_return', 0.0) * 100:.2f}%",
        "Annual Return": f"{metrics.get('annual_return', 0.0) * 100:.2f}%",
        "Max Drawdown": f"{metrics.get('max_drawdown', 0.0) * 100:.2f}%",
        "Win Rate": f"{metrics.get('win_rate', 0.0) * 100:.2f}%",
        "Trade Count": str(metrics.get("trade_count", 0)),
    }
