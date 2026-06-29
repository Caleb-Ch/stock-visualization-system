from __future__ import annotations

from dataclasses import dataclass
from contextlib import contextmanager
import os
from pathlib import Path
import time

import akshare as ak
import pandas as pd


@dataclass
class FetchConfig:
    adjust: str = "qfq"
    period: str = "daily"
    max_retries: int = 3
    retry_sleep_seconds: float = 1.5


CACHE_DIR = Path(__file__).resolve().parents[1] / "data_cache"


@contextmanager
def _temporary_disable_proxy():
    """
    In some environments a system proxy/VPN causes the AkShare upstream
    connection to fail. Here we temporarily remove the proxy environment
    variables and restore them afterwards so other user programs are not
    affected.
    """
    proxy_keys = [
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
    ]
    backup = {k: os.environ.get(k) for k in proxy_keys}
    no_proxy_backup = os.environ.get("NO_PROXY")
    no_proxy_backup_lower = os.environ.get("no_proxy")
    try:
        for k in proxy_keys:
            if k in os.environ:
                del os.environ[k]
        # Explicitly require the target domains to bypass the proxy
        os.environ["NO_PROXY"] = "localhost,127.0.0.1,.eastmoney.com"
        os.environ["no_proxy"] = "localhost,127.0.0.1,.eastmoney.com"
        yield
    finally:
        for k, v in backup.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        if no_proxy_backup is None:
            os.environ.pop("NO_PROXY", None)
        else:
            os.environ["NO_PROXY"] = no_proxy_backup
        if no_proxy_backup_lower is None:
            os.environ.pop("no_proxy", None)
        else:
            os.environ["no_proxy"] = no_proxy_backup_lower


def _normalize_df(df: pd.DataFrame) -> pd.DataFrame:
    # NOTE: the keys below are the Chinese column names returned by the
    # AkShare API and must stay unchanged so the rename matches the source data.
    rename_map = {
        "日期": "date",
        "开盘": "open",
        "收盘": "close",
        "最高": "high",
        "最低": "low",
        "成交量": "volume",
        "成交额": "amount",
        "振幅": "amplitude",
        "涨跌幅": "pct_chg",
        "涨跌额": "chg",
        "换手率": "turnover",
    }
    normalized = df.rename(columns=rename_map).copy()
    normalized["date"] = pd.to_datetime(normalized["date"])
    normalized = normalized.sort_values("date").reset_index(drop=True)

    numeric_cols = [
        "open",
        "close",
        "high",
        "low",
        "volume",
        "amount",
        "amplitude",
        "pct_chg",
        "chg",
        "turnover",
    ]
    for col in numeric_cols:
        if col in normalized.columns:
            normalized[col] = pd.to_numeric(normalized[col], errors="coerce")

    normalized = normalized.dropna(subset=["date", "open", "close", "high", "low"])
    normalized = normalized.ffill()
    return normalized


def _symbol_with_exchange(symbol: str) -> str:
    if symbol.startswith(("6", "9")):
        return f"sh{symbol}"
    if symbol.startswith(("0", "2", "3")):
        return f"sz{symbol}"
    return f"bj{symbol}"


def _fetch_hist_with_retry(symbol: str, start_date: str, end_date: str, cfg: FetchConfig) -> tuple[pd.DataFrame | None, Exception | None]:
    last_error: Exception | None = None
    raw = None
    for attempt in range(1, cfg.max_retries + 1):
        try:
            raw = ak.stock_zh_a_hist(
                symbol=symbol,
                period=cfg.period,
                start_date=start_date,
                end_date=end_date,
                adjust=cfg.adjust,
            )
            if raw is not None and not raw.empty:
                return raw, None
            last_error = ValueError("Empty data")
        except Exception as exc:  # noqa: BLE001
            last_error = exc

            err_msg = str(exc).lower()
            if "proxyerror" in err_msg or "unable to connect to proxy" in err_msg:
                try:
                    with _temporary_disable_proxy():
                        raw = ak.stock_zh_a_hist(
                            symbol=symbol,
                            period=cfg.period,
                            start_date=start_date,
                            end_date=end_date,
                            adjust=cfg.adjust,
                        )
                    if raw is not None and not raw.empty:
                        return raw, None
                    last_error = ValueError("Still returned empty data after disabling the proxy")
                except Exception as exc2:  # noqa: BLE001
                    last_error = exc2
        if attempt < cfg.max_retries:
            time.sleep(cfg.retry_sleep_seconds)
    return None, last_error


def _fetch_daily_fallback(symbol: str, start_date: str, end_date: str, cfg: FetchConfig) -> tuple[pd.DataFrame | None, Exception | None]:
    """
    Fallback interface: if stock_zh_a_hist has upstream fluctuations during a
    period, try stock_zh_a_daily.
    """
    if not hasattr(ak, "stock_zh_a_daily"):
        return None, ValueError("The current akshare version has no stock_zh_a_daily interface")

    last_error: Exception | None = None
    full_symbol = _symbol_with_exchange(symbol)
    for attempt in range(1, cfg.max_retries + 1):
        try:
            raw = ak.stock_zh_a_daily(symbol=full_symbol, adjust=cfg.adjust)
            if raw is None or raw.empty:
                last_error = ValueError("Fallback interface returned empty data")
            else:
                backup = raw.copy()
                if "date" in backup.columns:
                    backup["date"] = pd.to_datetime(backup["date"])
                    s = pd.to_datetime(start_date)
                    e = pd.to_datetime(end_date)
                    backup = backup[(backup["date"] >= s) & (backup["date"] <= e)]
                return backup, None
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            err_msg = str(exc).lower()
            if "proxyerror" in err_msg or "unable to connect to proxy" in err_msg:
                try:
                    with _temporary_disable_proxy():
                        raw = ak.stock_zh_a_daily(symbol=full_symbol, adjust=cfg.adjust)
                    if raw is not None and not raw.empty:
                        backup = raw.copy()
                        if "date" in backup.columns:
                            backup["date"] = pd.to_datetime(backup["date"])
                            s = pd.to_datetime(start_date)
                            e = pd.to_datetime(end_date)
                            backup = backup[(backup["date"] >= s) & (backup["date"] <= e)]
                        return backup, None
                except Exception as exc2:  # noqa: BLE001
                    last_error = exc2
        if attempt < cfg.max_retries:
            time.sleep(cfg.retry_sleep_seconds)
    return None, last_error


def _cache_path(symbol: str, start_date: str, end_date: str, adjust: str) -> Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    return CACHE_DIR / f"{symbol}_{start_date}_{end_date}_{adjust}.csv"


def _save_cache(df: pd.DataFrame, symbol: str, start_date: str, end_date: str, adjust: str) -> None:
    path = _cache_path(symbol, start_date, end_date, adjust)
    df.to_csv(path, index=False, encoding="utf-8-sig")


def _load_cache(symbol: str, start_date: str, end_date: str, adjust: str) -> pd.DataFrame | None:
    path = _cache_path(symbol, start_date, end_date, adjust)
    if not path.exists():
        return None
    try:
        cached = pd.read_csv(path)
        if cached.empty:
            return None
        return _normalize_df(cached)
    except Exception:  # noqa: BLE001
        return None


def fetch_stock_daily(symbol: str, start_date: str, end_date: str, config: FetchConfig | None = None) -> pd.DataFrame:
    cfg = config or FetchConfig()
    raw, hist_error = _fetch_hist_with_retry(symbol, start_date, end_date, cfg)
    if raw is not None and not raw.empty:
        normalized = _normalize_df(raw)
        _save_cache(normalized, symbol, start_date, end_date, cfg.adjust)
        return normalized

    fallback_raw, fallback_error = _fetch_daily_fallback(symbol, start_date, end_date, cfg)
    if fallback_raw is not None and not fallback_raw.empty:
        normalized = _normalize_df(fallback_raw)
        _save_cache(normalized, symbol, start_date, end_date, cfg.adjust)
        return normalized

    cached = _load_cache(symbol, start_date, end_date, cfg.adjust)
    if cached is not None and not cached.empty:
        return cached

    raise ValueError(
        f"No data fetched: symbol={symbol}, start={start_date}, end={end_date}, "
        f"possible causes=network fluctuation/interface rate limiting/code does not exist. "
        f"Primary interface error={hist_error}; fallback interface error={fallback_error}"
    )
