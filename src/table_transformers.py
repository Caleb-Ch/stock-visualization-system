from __future__ import annotations


def rename_signal_df(df):
    signal_df = df.loc[df["signal"] != 0, ["date", "close", "MA5", "MA20", "signal"]].copy()
    signal_df["Signal Type"] = signal_df["signal"].map({1: "Buy Signal", -1: "Sell Signal"})
    signal_df["Trigger"] = signal_df["signal"].map(
        {
            1: "MA5 ↑ MA20",
            -1: "MA5 ↓ MA20",
        }
    )
    signal_df = signal_df.rename(
        columns={
            "date": "Date",
            "close": "Close",
            "MA5": "MA5",
            "MA20": "MA20",
        }
    )
    return signal_df[["Date", "Close", "MA5", "MA20", "Signal Type", "Trigger"]]


def rename_raw_df(df):
    cols = [
        "date",
        "stock_code",
        "open",
        "close",
        "high",
        "low",
        "volume",
        "amount",
        "pct_chg",
        "MA5",
        "MA10",
        "MA20",
        "MA60",
        "DIF",
        "DEA",
        "MACD_HIST",
        "RSI",
    ]
    raw = df[[c for c in cols if c in df.columns]].tail(50).copy()
    return raw.rename(
        columns={
            "date": "Date",
            "open": "Open",
            "close": "Close",
            "high": "High",
            "low": "Low",
            "volume": "Volume",
            "amount": "Amount",
            "MA5": "MA5",
            "MA10": "MA10",
            "MA20": "MA20",
            "MA60": "MA60",
            "DIF": "DIF",
            "DEA": "DEA",
            "MACD_HIST": "MACD Hist",
            "RSI": "RSI",
        }
    )
