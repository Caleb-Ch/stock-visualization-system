from __future__ import annotations

import pandas as pd

from src.backtest import ma_cross_signals, run_simple_backtest
from src.indicators import compute_all_indicators


def build_period_df(df: pd.DataFrame, period: str) -> pd.DataFrame:
    if period == "Daily":
        period_df = df.copy()
    else:
        rule = "W-FRI" if period == "Weekly" else "ME"
        base_cols = ["date", "open", "high", "low", "close", "volume", "amount", "stock_code"]
        agg_df = df.copy()
        if "date" not in agg_df.columns:
            if isinstance(agg_df.index, pd.DatetimeIndex):
                agg_df = agg_df.reset_index().rename(columns={"index": "date"})
            else:
                raise KeyError("Missing 'date' column in data; cannot resample by period")
        agg_df["date"] = pd.to_datetime(agg_df["date"])
        agg_df = agg_df[[c for c in base_cols if c in agg_df.columns]].copy()
        agg_df = agg_df.set_index("date")
        period_df = agg_df.resample(rule).agg(
            {
                "open": "first",
                "high": "max",
                "low": "min",
                "close": "last",
                "volume": "sum",
                "amount": "sum",
                "stock_code": "last",
            }
        )
        period_df = period_df.dropna(subset=["open", "high", "low", "close"]).reset_index()

    period_df = period_df.sort_values("date").reset_index(drop=True)
    period_df = period_df.drop(
        columns=[c for c in ["signal", "position", "ret", "strategy_ret", "equity"] if c in period_df.columns],
        errors="ignore",
    )
    period_df = compute_all_indicators(period_df)
    period_df = ma_cross_signals(period_df, fast_col="MA5", slow_col="MA20")
    bt_period_df, _ = run_simple_backtest(period_df)
    return bt_period_df


def parse_custom_ma_periods(raw_text: str) -> list[int]:
    text = (raw_text or "").strip()
    if not text:
        return []
    result: list[int] = []
    for token in text.replace("，", ",").split(","):
        token = token.strip()
        if not token:
            continue
        if token.isdigit():
            value = int(token)
            if 2 <= value <= 250 and value not in result:
                result.append(value)
    return sorted(result)
