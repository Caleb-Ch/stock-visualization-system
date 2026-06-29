from __future__ import annotations

import numpy as np
import pandas as pd


def add_ma(df: pd.DataFrame, windows: tuple[int, ...] = (5, 10, 20, 60)) -> pd.DataFrame:
    out = df.copy()
    for w in windows:
        out[f"MA{w}"] = out["close"].rolling(window=w, min_periods=1).mean()
    return out


def add_macd(df: pd.DataFrame, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.DataFrame:
    out = df.copy()
    ema_fast = out["close"].ewm(span=fast, adjust=False).mean()
    ema_slow = out["close"].ewm(span=slow, adjust=False).mean()
    out["DIF"] = ema_fast - ema_slow
    out["DEA"] = out["DIF"].ewm(span=signal, adjust=False).mean()
    out["MACD_HIST"] = 2 * (out["DIF"] - out["DEA"])
    return out


def add_rsi(df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
    out = df.copy()
    diff = out["close"].diff()
    gain = diff.clip(lower=0)
    loss = -diff.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    out["RSI"] = 100 - (100 / (1 + rs))
    out["RSI"] = out["RSI"].fillna(50)
    return out


def add_kdj(df: pd.DataFrame, n: int = 9, k_smooth: int = 3, d_smooth: int = 3) -> pd.DataFrame:
    out = df.copy()
    low_n = out["low"].rolling(window=n, min_periods=1).min()
    high_n = out["high"].rolling(window=n, min_periods=1).max()
    rsv = (out["close"] - low_n) / (high_n - low_n).replace(0, np.nan) * 100
    rsv = rsv.fillna(50)
    out["K"] = rsv.ewm(alpha=1 / k_smooth, adjust=False).mean()
    out["D"] = out["K"].ewm(alpha=1 / d_smooth, adjust=False).mean()
    out["J"] = 3 * out["K"] - 2 * out["D"]
    return out


def add_boll(df: pd.DataFrame, period: int = 20, k: float = 2.0) -> pd.DataFrame:
    out = df.copy()
    out["BOLL_MID"] = out["close"].rolling(window=period, min_periods=1).mean()
    std = out["close"].rolling(window=period, min_periods=1).std(ddof=0)
    out["BOLL_UPPER"] = out["BOLL_MID"] + k * std
    out["BOLL_LOWER"] = out["BOLL_MID"] - k * std
    return out


def compute_all_indicators(df: pd.DataFrame) -> pd.DataFrame:
    out = add_ma(df)
    out = add_macd(out)
    out = add_rsi(out)
    out = add_kdj(out)
    out = add_boll(out)
    return out
