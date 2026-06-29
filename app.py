from __future__ import annotations

from datetime import date
import html
import traceback

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from src.backtest import format_metrics, ma_cross_signals, run_simple_backtest
from src.charting import (
    build_kdj_chart,
    build_macd_chart,
    build_price_chart,
    build_rsi_chart,
    build_volume_chart,
)
from src.data_fetcher import fetch_stock_daily
from src.indicators import compute_all_indicators
from src.analysis_helpers import build_period_df, parse_custom_ma_periods
from src.table_transformers import rename_raw_df, rename_signal_df
from src.ui_components import render_chart_with_internal_bar


st.set_page_config(page_title="Technical Indicator Visualization System for Quantitative Trading", layout="wide")
st.markdown(
    """
    <style>
    .small-note {color:#6b7280; font-size: 0.86rem; line-height:1.6;}
    .subtitle {color:#6b7280; font-size: 0.98rem; line-height:1.6; margin-bottom: 8px;}
    .analysis-main-title {
        font-size: 2.32rem;
        font-weight: 700;
        color: #1f2937;
        line-height: 1.25;
        margin: 0.65rem 0 0.35rem 0;
    }
    .analysis-status {
        color:#6b7280;
        font-size:0.93rem;
        line-height:1.55;
        background:#f9fafb;
        border:1px solid #e5e7eb;
        border-radius:8px;
        padding:8px 12px;
        margin:10px 0 10px 0;
    }
    .light-success {
        color:#047857;
        background:#ecfdf5;
        border:1px solid #a7f3d0;
        border-radius:8px;
        padding:8px 12px;
        font-size:0.9rem;
        line-height:1.45;
        margin-bottom:14px;
    }
    .chart-title {
        text-align: left;
        font-size: 1.15rem;
        font-weight: 700;
        margin: 0.7rem 0 0.42rem 0;
    }
    .chart-title-major {
        text-align: left;
        font-size: 1.38rem;
        font-weight: 700;
        color:#1f2937;
        margin: 0.95rem 0 0.45rem 0;
    }
    .chart-title-minor {
        text-align: left;
        font-size: 1.24rem;
        font-weight: 700;
        color:#1f2937;
        margin: 0.9rem 0 0.42rem 0;
    }
    .block-container {
        max-width: 1560px;
        padding-top: 1.45rem !important;
        padding-left: 28px !important;
        padding-right: 28px !important;
    }
    [data-testid="stSidebarContent"] {
        padding-top: 0.08rem;
    }
    section[data-testid="stSidebar"] div[data-testid="stVerticalBlock"] > div:first-child {
        padding-top: 0.01rem !important;
        margin-top: 0 !important;
    }
    section[data-testid="stSidebar"] h2 {
        font-size: 1.38rem !important;
        font-weight: 700 !important;
    }
    section[data-testid="stSidebar"] [data-baseweb="input"] {
        min-height: 42px;
        border-radius: 8px;
    }
    section[data-testid="stSidebar"] div[data-testid="stCheckbox"] {
        margin-bottom: -2px;
    }
    section[data-testid="stSidebar"] button[kind="secondary"] {
        border-radius: 8px;
    }
    section[data-testid="stSidebar"] button[kind="primary"] {
        background:#dc2626;
        border-color:#dc2626;
        border-radius:8px;
    }
    section[data-testid="stSidebar"] button[kind="primary"]:hover {
        background:#b91c1c;
        border-color:#b91c1c;
    }
    div[data-testid="stMetric"] {
        background:#f9fafb;
        border:1px solid #e5e7eb;
        border-radius:10px;
        padding:8px 10px;
    }
    div[data-testid="stMetricLabel"] {
        color:#6b7280 !important;
        font-size:0.9rem !important;
        font-weight:500 !important;
    }
    div[data-testid="stMetricValue"] {
        font-size:2.08rem !important;
        font-weight:600 !important;
        color:#1f2937 !important;
    }
    div[data-testid="stMetricDelta"] {
        font-size:0.9rem !important;
    }
    div[data-testid="stHorizontalBlock"] > div button[kind="primary"] {
        background:#dc2626;
        border-color:#dc2626;
        border-radius:8px;
        min-height:42px;
    }
    div[data-testid="stHorizontalBlock"] > div button[kind="primary"]:hover {
        background:#b91c1c;
        border-color:#b91c1c;
    }
    div[data-testid="stHorizontalBlock"] > div button[kind="secondary"] {
        border:1px solid #e5e7eb;
        background:#ffffff;
        color:#374151;
        border-radius:8px;
        min-height:42px;
    }
    div[data-testid="stDataFrame"] div[role="columnheader"] {
        background:#f9fafb !important;
    }
    div[data-testid="stDataFrame"] div[role="row"] {
        min-height:30px;
    }
    div[data-testid="stDataFrame"] div[role="row"]:hover {
        background:#f3f4f6 !important;
    }
    .center-alert {
        position: fixed;
        top: 45%;
        left: 50%;
        transform: translate(-50%, -50%);
        z-index: 1000000;
        background: #fff7ed;
        border: 1px solid #fb923c;
        color: #9a3412;
        border-radius: 10px;
        padding: 12px 18px;
        box-shadow: 0 6px 16px rgba(0,0,0,0.12);
        font-size: 15px;
        font-weight: 500;
        min-width: 320px;
        text-align: center;
    }
    .quote-board {
        border: 1px solid #e5e7eb;
        border-radius: 8px;
        padding: 8px 12px;
        background: #ffffff;
        margin: 4px 0 10px 0;
        font-size: 14px;
        line-height: 1.75;
    }
    .quote-board .line {
        display: flex;
        flex-wrap: wrap;
        gap: 14px;
    }
    .quote-board .k {
        color: #6b7280;
        margin-right: 4px;
    }
    .home-shell {
        max-width: 1180px;
        margin: 0 auto;
        padding: 8px 8px 10px 8px;
    }
    .home-hero {
        text-align: center;
        margin-bottom: 24px;
    }
    .home-title {
        font-size: 2.0rem;
        font-weight: 700;
        color: #0f172a;
        margin: 0.1rem 0 0.45rem 0;
        letter-spacing: 0.4px;
    }
    .home-sub {
        color: #475569;
        font-size: 1rem;
        line-height: 1.75;
        margin: 0;
    }
    .home-grid {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 14px;
        margin-top: 34px;
    }
    .home-card {
        background: #ffffff;
        border: 1px solid #e8edf3;
        border-radius: 12px;
        padding: 14px 16px;
        box-shadow: 0 1px 2px rgba(2, 6, 23, 0.04);
    }
    .home-card-title {
        font-size: 1.05rem;
        font-weight: 650;
        color: #0f172a;
        margin-bottom: 6px;
    }
    .home-card-desc {
        color: #475569;
        font-size: 0.95rem;
        line-height: 1.65;
    }
    @media (max-width: 900px) {
      .home-grid { grid-template-columns: 1fr; }
      .home-title { font-size: 1.6rem; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

STOCK_NAME_MAP = {
    "600519": "Kweichow Moutai",
    "000001": "Ping An Bank",
    "300750": "CATL",
    "002594": "BYD",
    "601318": "Ping An Insurance",
}

TODAY = date.today()
MIN_DATE = date(2010, 1, 1)
COMMON_STOCK_OPTIONS = [
    "Select a stock",
    "Kweichow Moutai (600519)",
    "Ping An Bank (000001)",
    "CATL (300750)",
    "BYD (002594)",
    "Ping An Insurance (601318)",
]
COMMON_STOCK_CODE_MAP = {
    "Kweichow Moutai (600519)": "600519",
    "Ping An Bank (000001)": "000001",
    "CATL (300750)": "300750",
    "BYD (002594)": "002594",
    "Ping An Insurance (601318)": "601318",
}


def init_state() -> None:
    defaults = {
        "page": "home",
        "query_symbol": "",
        "query_start": None,
        "query_end": None,
        "loaded_df": None,
        "loaded_metrics": None,
        "loaded_params": None,
        "last_load_ok_message": "",
        "show_ma": True,
        "show_boll": True,
        "show_macd": False,
        "show_rsi": False,
        "show_kdj": False,
        "show_signal": False,
        "period": "Daily",
        "common_stock_select": "Select a stock",
        "sync_from_common_stock": False,
        "enable_custom_settings": False,
        "enable_custom_ma": False,
        "enable_custom_boll": False,
        "custom_ma_extra_text": "",
        "custom_boll_period": 20,
        "custom_boll_k": 2.0,
        "global_alert_message": "",
        "pending_reset": False,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def normalize_symbol(symbol: str) -> str:
    return (symbol or "").strip()


def resolve_stock_name(symbol: str) -> str:
    return STOCK_NAME_MAP.get(symbol, "To be identified after loading")


def show_popup(message: str, icon: str = "⚠️") -> None:
    st.session_state["global_alert_message"] = f"{icon} {message}"


def render_center_alert() -> None:
    msg = st.session_state.get("global_alert_message", "")
    if msg:
        safe_msg = html.escape(msg).replace("'", "\\'")
        components.html(
            f"""
            <script>
            (function(){{
              const parentDoc = window.parent.document;
              const old = parentDoc.getElementById('global-center-alert');
              if (old) old.remove();
              const box = parentDoc.createElement('div');
              box.id = 'global-center-alert';
              box.className = 'center-alert';
              box.innerHTML = `<span>{safe_msg}</span>
                <button id="global-center-alert-close"
                  style="margin-left:12px;border:none;background:transparent;color:#9a3412;font-size:18px;cursor:pointer;line-height:1;"
                  aria-label="Close alert" title="Close">×</button>`;
              parentDoc.body.appendChild(box);
              const closeBtn = parentDoc.getElementById('global-center-alert-close');
              if (closeBtn) {{
                closeBtn.onclick = function() {{
                  const el = parentDoc.getElementById('global-center-alert');
                  if (el) el.remove();
                }};
              }}
              window.setTimeout(function() {{
                const el = parentDoc.getElementById('global-center-alert');
                if (el) el.remove();
              }}, 6000);
            }})();
            </script>
            """,
            height=0,
            width=0,
        )
        st.session_state["global_alert_message"] = ""


def validate_query(symbol: str, start_dt, end_dt) -> list[str]:
    errors: list[str] = []
    if not (symbol.isdigit() and len(symbol) == 6):
        errors.append("Invalid stock format. Please enter a valid 6-digit stock code")
    if start_dt is None:
        errors.append("Please select a start date first")
    if end_dt is None:
        errors.append("Please select an end date first")
    if start_dt is not None and end_dt is not None and start_dt > end_dt:
        errors.append("The start date cannot be later than the end date.")
    if end_dt is not None and end_dt > TODAY:
        errors.append("The end date cannot be later than today.")
    if start_dt is not None and start_dt < MIN_DATE:
        errors.append("The start date cannot be earlier than 2010-01-01.")
    return errors


def query_changed(symbol: str, start_dt, end_dt) -> bool:
    loaded = st.session_state.get("loaded_params")
    if not loaded:
        return False
    start_text = start_dt.strftime("%Y%m%d") if start_dt else ""
    end_text = end_dt.strftime("%Y%m%d") if end_dt else ""
    return any(
        [
            loaded.get("symbol") != symbol,
            loaded.get("start") != start_text,
            loaded.get("end") != end_text,
        ]
    )


@st.cache_data(ttl=1800, show_spinner=False)
def load_and_prepare(symbol: str, start_date: str, end_date: str):
    df = fetch_stock_daily(symbol=symbol, start_date=start_date, end_date=end_date)
    df["stock_code"] = symbol
    df = compute_all_indicators(df)
    df = ma_cross_signals(df, fast_col="MA5", slow_col="MA20")
    bt_df, metrics = run_simple_backtest(df)
    return bt_df, metrics


def reset_analysis_state() -> None:
    st.session_state["query_symbol"] = ""
    st.session_state["query_start"] = None
    st.session_state["query_end"] = None
    st.session_state["common_stock_select"] = "Select a stock"
    st.session_state["show_ma"] = True
    st.session_state["show_boll"] = True
    st.session_state["show_macd"] = False
    st.session_state["show_rsi"] = False
    st.session_state["show_kdj"] = False
    st.session_state["show_signal"] = False
    st.session_state["period"] = "Daily"
    st.session_state["enable_custom_settings"] = False
    st.session_state["enable_custom_ma"] = False
    st.session_state["enable_custom_boll"] = False
    st.session_state["custom_ma_extra_text"] = ""
    st.session_state["custom_boll_period"] = 20
    st.session_state["custom_boll_k"] = 2.0
    st.session_state["loaded_df"] = None
    st.session_state["loaded_metrics"] = None
    st.session_state["loaded_params"] = None
    st.session_state["last_load_ok_message"] = ""


def render_home() -> None:
    st.markdown(
        """
        <div class="home-shell">
          <div class="home-hero">
            <div class="home-title">Technical Indicator Visualization System for Quantitative Trading</div>
            <p class="home-sub">A multi-indicator linked visual analysis platform based on A-share historical market data</p>
            <p class="home-sub">Supports candlestick, volume, MA, BOLL, MACD, RSI, KDJ, and buy/sell signal analysis</p>
          </div>
          <div class="home-grid">
            <div class="home-card">
              <div class="home-card-title">📈 Data Fetching</div>
              <div class="home-card-desc">Fetch A-share historical daily data via AkShare, with field standardization and basic cleaning.</div>
            </div>
            <div class="home-card">
              <div class="home-card-title">🧮 Indicator Computation</div>
              <div class="home-card-desc">Compute common technical indicators such as MA, BOLL, MACD, RSI, and KDJ.</div>
            </div>
            <div class="home-card">
              <div class="home-card-title">📊 Visualization</div>
              <div class="home-card-desc">Display candlestick, volume, and multi-indicator charts, with time-range zooming and indicator inspection.</div>
            </div>
            <div class="home-card">
              <div class="home-card-title">🔔 Signal Analysis</div>
              <div class="home-card-desc">Generate buy/sell observation signals based on the MA5 / MA20 golden-cross & death-cross, and show statistics.</div>
            </div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown("<div style='height:34px;'></div>", unsafe_allow_html=True)
    left, center, right = st.columns([2, 1.6, 2])
    with center:
        if st.button("Start Analysis", key="home_start_analysis", type="primary", use_container_width=True):
            st.session_state["page"] = "analysis"
            st.session_state["show_ma"] = True
            st.session_state["show_boll"] = True
            st.session_state["show_macd"] = False
            st.session_state["show_rsi"] = False
            st.session_state["show_kdj"] = False
            st.session_state["show_signal"] = False
            st.session_state["custom_boll_k"] = 2.0
            st.session_state["custom_boll_period"] = 20
            st.rerun()
def render_quote_board(df: pd.DataFrame, quote_dom_prefix: str = "quote") -> None:
    latest = df.iloc[-1]
    prev_close = df["close"].iloc[-2] if len(df) > 1 else latest["close"]
    diff = float(latest["close"] - prev_close)
    pct = float((diff / prev_close) * 100) if prev_close else 0.0
    diff_color = "#d62828" if diff >= 0 else "#0a8f39"
    ma5_color = "#7c3aed"
    ma20_color = "#7c2d12"
    boll_up_color = "#1e3a8a"
    boll_mid_color = "#1d4ed8"
    boll_low_color = "#1e40af"
    st.markdown(
        f"""
        <div class="quote-board">
            <div class="line">
                <span><span class="k">Date:</span><span id="{quote_dom_prefix}-date" style="color:#111111;">{latest['date'].strftime("%Y-%m-%d")}</span></span>
                <span><span class="k">Open:</span><span id="{quote_dom_prefix}-open" style="color:{diff_color};">{latest['open']:.2f}</span></span>
                <span><span class="k">High:</span><span id="{quote_dom_prefix}-high" style="color:{diff_color};">{latest['high']:.2f}</span></span>
                <span><span class="k">Low:</span><span id="{quote_dom_prefix}-low" style="color:{diff_color};">{latest['low']:.2f}</span></span>
                <span><span class="k">Close:</span><span id="{quote_dom_prefix}-close" style="color:{diff_color};">{latest['close']:.2f}</span></span>
                <span><span class="k">Change:</span><span id="{quote_dom_prefix}-diff" style="color:{diff_color};">{diff:.2f}</span></span>
                <span><span class="k">Change %:</span><span id="{quote_dom_prefix}-pct" style="color:{diff_color};">{pct:.2f}%</span></span>
            </div>
            <div class="line">
                <span style="color:{ma5_color};"><span class="k" style="color:{ma5_color};">MA5:</span><span id="{quote_dom_prefix}-ma5">{latest.get('MA5', 0.0):.2f}</span></span>
                <span style="color:{ma20_color};"><span class="k" style="color:{ma20_color};">MA20:</span><span id="{quote_dom_prefix}-ma20">{latest.get('MA20', 0.0):.2f}</span></span>
                <span style="color:{boll_up_color};"><span class="k" style="color:{boll_up_color};">BOLL Upper:</span><span id="{quote_dom_prefix}-bollup">{latest.get('BOLL_UPPER', 0.0):.2f}</span></span>
                <span style="color:{boll_mid_color};"><span class="k" style="color:{boll_mid_color};">BOLL Mid:</span><span id="{quote_dom_prefix}-bollmid">{latest.get('BOLL_MID', 0.0):.2f}</span></span>
                <span style="color:{boll_low_color};"><span class="k" style="color:{boll_low_color};">BOLL Lower:</span><span id="{quote_dom_prefix}-bolllow">{latest.get('BOLL_LOWER', 0.0):.2f}</span></span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_linked_chart_with_internal_bars(
    chart_html: str,
    show_macd: bool,
    show_rsi: bool,
    show_kdj: bool,
    height_px: int = 1020,
) -> None:
    panels = ["kline", "volume"]
    if show_macd:
        panels.append("macd")
    if show_rsi:
        panels.append("rsi")
    if show_kdj:
        panels.append("kdj")
    heights = {"kline": 34, "volume": 12, "macd": 12, "rsi": 12, "kdj": 12}
    top = 6
    panel_layout: dict[str, dict[str, float]] = {}
    for p in panels:
        panel_layout[p] = {"top": top, "height": heights[p]}
        top += heights[p] + 4

    def bar(top_percent: float, html_content: str) -> str:
        return f"""
        <div style="
            position:absolute;
            left:120px;
            right:24px;
            top:{top_percent:.2f}%;
            background:rgba(248,250,252,0.72);
            padding:2px 8px;
            font-size:13px;
            color:#334155;
            z-index:20;
            pointer-events:none;
            border-radius:4px;
            line-height:1.6;
        ">{html_content}</div>
        """

    bars_html = []
    bars_html.append(
        bar(
            panel_layout["kline"]["top"] + 0.35,
            "Date: <span id='quote-date'>--</span>&nbsp;&nbsp;Open: <span id='quote-open'>--</span>&nbsp;&nbsp;High: <span id='quote-high'>--</span>&nbsp;&nbsp;Low: <span id='quote-low'>--</span>&nbsp;&nbsp;Close: <span id='quote-close'>--</span>&nbsp;&nbsp;Change: <span id='quote-diff'>--</span>&nbsp;&nbsp;Change %: <span id='quote-pct'>--</span><br/>"
            "<span style='color:#7c3aed'>MA5: <span id='quote-ma5'>--</span></span>&nbsp;&nbsp;"
            "<span style='color:#7c2d12'>MA20: <span id='quote-ma20'>--</span></span>&nbsp;&nbsp;"
            "<span style='color:#1e3a8a'>BOLL Upper: <span id='quote-bollup'>--</span></span>&nbsp;&nbsp;"
            "<span style='color:#1d4ed8'>BOLL Mid: <span id='quote-bollmid'>--</span></span>&nbsp;&nbsp;"
            "<span style='color:#1e40af'>BOLL Lower: <span id='quote-bolllow'>--</span></span>",
        )
    )
    bars_html.append(
        bar(
            panel_layout["volume"]["top"] + 0.2,
            "Volume: <span id='volpanel-volume'>--</span>&nbsp;&nbsp;Amount: <span id='volpanel-amount'>--</span>&nbsp;&nbsp;Turnover: <span id='volpanel-turnover'>--</span>",
        )
    )
    if show_macd:
        bars_html.append(
            bar(
                panel_layout["macd"]["top"] + 0.2,
                "DIF: <span id='macdpanel-dif'>--</span>&nbsp;&nbsp;DEA: <span id='macdpanel-dea'>--</span>&nbsp;&nbsp;MACD Hist: <span id='macdpanel-hist'>--</span>",
            )
        )
    if show_rsi:
        bars_html.append(
            bar(
                panel_layout["rsi"]["top"] + 0.2,
                "RSI: <span id='rsipanel-value'>--</span>&nbsp;&nbsp;Status: <span id='rsipanel-status'>--</span>",
            )
        )
    if show_kdj:
        bars_html.append(
            bar(
                panel_layout["kdj"]["top"] + 0.2,
                "K: <span id='kdjpanel-k'>--</span>&nbsp;&nbsp;D: <span id='kdjpanel-d'>--</span>&nbsp;&nbsp;J: <span id='kdjpanel-j'>--</span>",
            )
        )

    components.html(
        f"""
        <div style="position:relative; width:100%; height:{height_px}px; background:#fff;">
            {chart_html}
            {''.join(bars_html)}
        </div>
        """,
        height=height_px,
        scrolling=True,
    )


def on_common_stock_change() -> None:
    sel = st.session_state.get("common_stock_select", "Select a stock")
    if sel != "Select a stock":
        st.session_state["query_symbol"] = COMMON_STOCK_CODE_MAP.get(sel, "")


def on_symbol_change() -> None:
    symbol = normalize_symbol(st.session_state.get("query_symbol", ""))
    st.session_state["query_symbol"] = symbol
    sel = st.session_state.get("common_stock_select", "Select a stock")
    if sel != "Select a stock":
        selected_code = COMMON_STOCK_CODE_MAP.get(sel, "")
        if symbol != selected_code:
            st.session_state["common_stock_select"] = "Select a stock"


def render_analysis() -> None:
    if st.session_state.get("pending_reset"):
        reset_analysis_state()
        st.session_state["pending_reset"] = False

    with st.sidebar:
        if st.button("Back to Home", use_container_width=True):
            st.session_state["page"] = "home"
            st.rerun()
        st.header("Parameters")
        st.text_input(
            "Stock Code",
            key="query_symbol",
            on_change=on_symbol_change,
            placeholder="Enter a 6-digit stock code",
        )
        st.selectbox(
            "Common Stocks",
            COMMON_STOCK_OPTIONS,
            key="common_stock_select",
            on_change=on_common_stock_change,
        )
        st.date_input(
            "Start Date",
            key="query_start",
            min_value=MIN_DATE,
            max_value=TODAY,
            help="Default suggestion: 2025-01-01",
        )
        st.date_input(
            "End Date",
            key="query_end",
            min_value=MIN_DATE,
            max_value=TODAY,
            help="Default suggestion: today",
        )

        st.markdown("### Indicators")
        st.checkbox("MA", key="show_ma")
        st.checkbox("BOLL", key="show_boll")
        st.checkbox("MACD", key="show_macd")
        st.checkbox("RSI", key="show_rsi")
        st.checkbox("KDJ", key="show_kdj")
        st.checkbox("Buy/Sell Signals", key="show_signal")

        st.markdown("### Custom Indicator Settings")
        st.checkbox("Custom indicator settings", key="enable_custom_settings")
        if st.session_state["enable_custom_settings"]:
            st.checkbox("Enable custom MA parameters", key="enable_custom_ma")
            if st.session_state["enable_custom_ma"]:
                st.text_input(
                    "Custom MA periods (comma-separated)",
                    key="custom_ma_extra_text",
                    placeholder="e.g. 15,30",
                )

            st.checkbox("Enable custom BOLL parameters", key="enable_custom_boll")
            if st.session_state["enable_custom_boll"]:
                c3, c4 = st.columns(2)
                c3.number_input(
                    "BOLL Period",
                    min_value=10,
                    max_value=60,
                    key="custom_boll_period",
                    step=1,
                )
                c4.number_input(
                    "BOLL Multiplier",
                    min_value=1.0,
                    max_value=4.0,
                    key="custom_boll_k",
                    step=0.1,
                )
        else:
            st.session_state["enable_custom_ma"] = False
            st.session_state["enable_custom_boll"] = False
            st.session_state["custom_ma_extra_text"] = ""

        reset_col, analyze_col = st.columns(2)
        reset_btn = reset_col.button("Reset", use_container_width=True)
        load_btn = analyze_col.button("Analyze Data", use_container_width=True, type="primary")

        if reset_btn:
            st.session_state["pending_reset"] = True
            st.rerun()

    symbol = normalize_symbol(st.session_state["query_symbol"])

    start_dt = st.session_state["query_start"]
    end_dt = st.session_state["query_end"]
    errors = validate_query(symbol, start_dt, end_dt)

    if load_btn:
        if errors:
            # Show a dedicated message for an invalid code format; otherwise show the first error
            if any("Invalid stock format" in err for err in errors):
                show_popup("Invalid stock format. Please enter a valid 6-digit stock code")
            else:
                show_popup(errors[0])
        else:
            try:
                load_status = st.empty()
                try:
                    with load_status.container():
                        st.markdown("<div style='height: 60px;'></div>", unsafe_allow_html=True)
                        with st.spinner("Fetching data and computing indicators..."):
                            bt_df, metrics = load_and_prepare(
                                symbol=symbol,
                                start_date=start_dt.strftime("%Y%m%d"),
                                end_date=end_dt.strftime("%Y%m%d"),
                            )
                finally:
                    load_status.empty()
                st.session_state["loaded_df"] = bt_df
                st.session_state["loaded_metrics"] = metrics
                st.session_state["loaded_params"] = {
                    "symbol": symbol,
                    "start": start_dt.strftime("%Y%m%d"),
                    "end": end_dt.strftime("%Y%m%d"),
                }
                st.session_state["last_load_ok_message"] = f"Data loaded successfully: {len(bt_df)} daily records."
            except Exception as e:
                show_popup("Failed to fetch data. Please enter a valid stock code and try again")
                with st.sidebar.expander("Expand to view detailed error"):
                    st.code(str(e))
                    st.code(traceback.format_exc())

    if st.session_state["loaded_df"] is None:
        st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)
        st.info("Enter the stock code and date range on the left, choose technical indicators, then click \"Analyze Data\".")
        render_center_alert()
        return

    if query_changed(symbol, start_dt, end_dt):
        st.warning("Parameters changed. Click \"Analyze Data\" to update the charts.")

    bt_df = st.session_state["loaded_df"]
    loaded_params = st.session_state["loaded_params"]
    title_symbol = loaded_params["symbol"]
    title_start = f"{loaded_params['start'][0:4]}-{loaded_params['start'][4:6]}-{loaded_params['start'][6:8]}"
    title_end = f"{loaded_params['end'][0:4]}-{loaded_params['end'][4:6]}-{loaded_params['end'][6:8]}"

    st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
    st.markdown(f"<div class='analysis-main-title'>{resolve_stock_name(title_symbol)} ({title_symbol}) Technical Indicator Visualization Analysis</div>", unsafe_allow_html=True)
    st.markdown(f"<div class='subtitle'>Data range: {title_start} to {title_end} | Source: AkShare</div>", unsafe_allow_html=True)
    current_period = st.session_state["period"]
    current_count = len(bt_df) if current_period == "Daily" else len(build_period_df(bt_df, current_period))
    st.markdown(f"<div class='light-success'>Data loaded successfully: {current_count} {current_period} records.</div>", unsafe_allow_html=True)

    period_cols = st.columns(3)
    next_period = st.session_state["period"]
    if period_cols[0].button("Daily", use_container_width=True, type="primary" if st.session_state["period"] == "Daily" else "secondary"):
        next_period = "Daily"
    if period_cols[1].button("Weekly", use_container_width=True, type="primary" if st.session_state["period"] == "Weekly" else "secondary"):
        next_period = "Weekly"
    if period_cols[2].button("Monthly", use_container_width=True, type="primary" if st.session_state["period"] == "Monthly" else "secondary"):
        next_period = "Monthly"
    if next_period != st.session_state["period"]:
        st.session_state["period"] = next_period
        st.rerun()

    chart_df = build_period_df(bt_df, st.session_state["period"])
    _, chart_metrics = run_simple_backtest(chart_df)

    st.markdown("<div class='small-note' style='margin:8px 0 6px 0;font-weight:600;'>Market Overview</div>", unsafe_allow_html=True)
    info_cols = st.columns(4)
    latest = chart_df.iloc[-1]
    prev_close = chart_df["close"].iloc[-2] if len(chart_df) > 1 else latest["close"]
    info_cols[0].metric("Latest Close", f"{latest['close']:.2f}")
    info_cols[1].metric("Latest Change", f"{(latest['close'] - prev_close):.2f}")
    info_cols[2].metric("Latest Volume", f"{latest.get('volume', 0):,.0f}")
    info_cols[3].metric("Current Period", st.session_state["period"])

    st.markdown("<div class='small-note' style='margin:12px 0 6px 0;font-weight:600;'>Signal Statistics</div>", unsafe_allow_html=True)
    metric_cols = st.columns(5)
    metric_items = format_metrics(chart_metrics)
    display_names = {
        "Total Return": "Simulated Signal Return",
        "Annual Return": "Simulated Annual Return",
        "Max Drawdown": "Simulated Max Drawdown",
        "Win Rate": "Signal Win Rate",
        "Trade Count": "Signal Count",
    }
    for col, (name, value) in zip(metric_cols, metric_items.items()):
        col.metric(display_names.get(name, name), value)
    st.markdown(
        "<div class='small-note'>Note: the statistics above are based on a historical signal backtest of the MA5 / MA20 golden-cross & death-cross rule, for case analysis only and not real trading advice.</div>",
        unsafe_allow_html=True,
    )
    st.divider()

    custom_ma_periods: list[int] = []
    if st.session_state["show_ma"] and st.session_state["enable_custom_settings"] and st.session_state["enable_custom_ma"]:
        custom_ma_periods = parse_custom_ma_periods(st.session_state["custom_ma_extra_text"])

    effective_boll_k = 2.0
    effective_boll_period = 20
    if st.session_state["enable_custom_settings"] and st.session_state["enable_custom_boll"]:
        effective_boll_k = float(st.session_state["custom_boll_k"])
        effective_boll_period = int(st.session_state["custom_boll_period"])

    st.markdown("<div class='chart-title-major'>Candlestick Chart</div>", unsafe_allow_html=True)
    price_chart = build_price_chart(
        df=chart_df,
        show_ma=st.session_state["show_ma"],
        show_boll=st.session_state["show_boll"],
        show_signal=st.session_state["show_signal"],
        custom_ma_periods=custom_ma_periods,
        boll_std_k=effective_boll_k,
        boll_period=effective_boll_period,
        quote_dom_prefix="quote",
        height="620px",
    )
    render_chart_with_internal_bar(
        chart_html=price_chart.render_embed(),
        bar_html=(
            "<span style='color:#111111;'>Date: <span id='quote-date' style='color:#111111;'>--</span></span>&nbsp;&nbsp;"
            "<span style='color:#111111;'>Open: <span id='quote-open'>--</span></span>&nbsp;&nbsp;"
            "<span style='color:#111111;'>High: <span id='quote-high'>--</span></span>&nbsp;&nbsp;"
            "<span style='color:#111111;'>Low: <span id='quote-low'>--</span></span>&nbsp;&nbsp;"
            "<span style='color:#111111;'>Close: <span id='quote-close'>--</span></span>&nbsp;&nbsp;"
            "<span style='color:#111111;'>Change: <span id='quote-diff'>--</span></span>&nbsp;&nbsp;"
            "<span style='color:#111111;'>Change %: <span id='quote-pct'>--</span></span><br/>"
            "<span style='color:#7c3aed'>MA5: <span id='quote-ma5'>--</span></span>&nbsp;&nbsp;"
            "<span style='color:#7c2d12'>MA20: <span id='quote-ma20'>--</span></span>&nbsp;&nbsp;"
            "<span style='color:#1e3a8a'>BOLL Upper: <span id='quote-bollup'>--</span></span>&nbsp;&nbsp;"
            "<span style='color:#1d4ed8'>BOLL Mid: <span id='quote-bollmid'>--</span></span>&nbsp;&nbsp;"
            "<span style='color:#1e40af'>BOLL Lower: <span id='quote-bolllow'>--</span></span>"
        ),
        height_px=620,
        zoom_title="Candlestick Chart",
        zoom_payload=[],
    )
    st.markdown("<div style='height:16px;'></div>", unsafe_allow_html=True)

    st.markdown("<div class='chart-title-minor'>Volume</div>", unsafe_allow_html=True)
    volume_chart = build_volume_chart(chart_df, panel_dom_prefix="volpanel", height="340px")
    render_chart_with_internal_bar(
        chart_html=volume_chart.render_embed(),
        bar_html=(
            "Volume: <span id='volpanel-volume'>--</span>&nbsp;&nbsp;"
            "Amount: <span id='volpanel-amount'>--</span>&nbsp;&nbsp;"
            "Turnover: <span id='volpanel-turnover'>--</span>"
        ),
        height_px=340,
        zoom_title="Volume",
        zoom_payload=[
            {
                "volume": float(v),
                "amount": float(a),
                "turnover": float(t),
            }
            for v, a, t in zip(
                (chart_df["volume"].fillna(0) / 10000.0).tolist(),
                (chart_df["amount"].fillna(0) / 100000000.0).tolist() if "amount" in chart_df.columns else [0.0] * len(chart_df),
                chart_df["turnover"].fillna(0).tolist() if "turnover" in chart_df.columns else [0.0] * len(chart_df),
            )
        ],
    )
    st.markdown("<div style='height:16px;'></div>", unsafe_allow_html=True)

    if st.session_state["show_macd"]:
        st.markdown("<div class='chart-title-minor'>MACD</div>", unsafe_allow_html=True)
        macd_chart = build_macd_chart(chart_df, panel_dom_prefix="macdpanel", height="380px")
        render_chart_with_internal_bar(
            chart_html=macd_chart.render_embed(),
            bar_html=(
                "DIF: <span id='macdpanel-dif'>--</span>&nbsp;&nbsp;"
                "DEA: <span id='macdpanel-dea'>--</span>&nbsp;&nbsp;"
                "MACD Hist: <span id='macdpanel-hist'>--</span>"
            ),
            height_px=380,
            zoom_title="MACD",
            zoom_payload=[
                {
                    "dif": float(a),
                    "dea": float(b),
                    "hist": float(c),
                }
                for a, b, c in zip(
                    chart_df["DIF"].fillna(0).tolist(),
                    chart_df["DEA"].fillna(0).tolist(),
                    chart_df["MACD_HIST"].fillna(0).tolist(),
                )
            ],
        )
        st.markdown("<div style='height:16px;'></div>", unsafe_allow_html=True)

    if st.session_state["show_rsi"]:
        st.markdown("<div class='chart-title-minor'>RSI</div>", unsafe_allow_html=True)
        rsi_chart = build_rsi_chart(chart_df, panel_dom_prefix="rsipanel", height="370px")
        render_chart_with_internal_bar(
            chart_html=rsi_chart.render_embed(),
            bar_html="RSI: <span id='rsipanel-value'>--</span>&nbsp;&nbsp;Status: <span id='rsipanel-status'>--</span>",
            height_px=370,
            zoom_title="RSI",
            zoom_payload=[{"rsi": float(x)} for x in chart_df["RSI"].fillna(0).tolist()],
        )
        st.markdown("<div style='height:16px;'></div>", unsafe_allow_html=True)

    if st.session_state["show_kdj"]:
        st.markdown("<div class='chart-title-minor'>KDJ</div>", unsafe_allow_html=True)
        kdj_chart = build_kdj_chart(chart_df, panel_dom_prefix="kdjpanel", height="370px")
        render_chart_with_internal_bar(
            chart_html=kdj_chart.render_embed(),
            bar_html=(
                "K: <span id='kdjpanel-k'>--</span>&nbsp;&nbsp;"
                "D: <span id='kdjpanel-d'>--</span>&nbsp;&nbsp;"
                "J: <span id='kdjpanel-j'>--</span>"
            ),
            height_px=370,
            zoom_title="KDJ",
            zoom_payload=[
                {"k": float(a), "d": float(b), "j": float(c)}
                for a, b, c in zip(
                    chart_df["K"].fillna(0).tolist(),
                    chart_df["D"].fillna(0).tolist(),
                    chart_df["J"].fillna(0).tolist(),
                )
            ],
        )
        st.markdown("<div style='height:16px;'></div>", unsafe_allow_html=True)

    st.divider()
    st.markdown("### Trading Signal Records")
    signal_df = rename_signal_df(chart_df).tail(20)
    search_signal = st.text_input("Search signals (by date or signal type)", value="")
    if search_signal:
        signal_df = signal_df[
            signal_df["Date"].astype(str).str.contains(search_signal)
            | signal_df["Signal Type"].astype(str).str.contains(search_signal)
        ]
    if signal_df.empty:
        st.info("Empty")
    else:
        def _signal_style(val: str) -> str:
            if val == "Buy Signal":
                return "background-color:#dcfce7;color:#166534;border-radius:6px;"
            if val == "Sell Signal":
                return "background-color:#fee2e2;color:#991b1b;border-radius:6px;"
            return ""

        styled_signal = signal_df.style.applymap(_signal_style, subset=["Signal Type"])
        styled_signal = styled_signal.set_properties(subset=["Date", "Signal Type", "Trigger"], **{"text-align": "left"})
        numeric_signal_cols = [c for c in ["Close", "MA5", "MA20"] if c in signal_df.columns]
        if numeric_signal_cols:
            styled_signal = styled_signal.set_properties(subset=numeric_signal_cols, **{"text-align": "right"})
        st.dataframe(styled_signal, use_container_width=True, hide_index=True)
    st.download_button(
        "Download Signals CSV",
        data=signal_df.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"signals_{title_symbol}.csv",
        mime="text/csv",
        use_container_width=True,
    )
    st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)
    st.divider()
    st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)

    table_title_col, table_toggle_col = st.columns([8, 2])
    with table_title_col:
        st.markdown("### Market & Indicator Data")
    with table_toggle_col:
        if "show_more_raw_fields" not in st.session_state:
            st.session_state["show_more_raw_fields"] = False
        toggle_label = "⚙ Hide more fields" if st.session_state["show_more_raw_fields"] else "⚙ Show more fields"
        if st.button(toggle_label, key="toggle_more_raw_fields", use_container_width=True):
            st.session_state["show_more_raw_fields"] = not st.session_state["show_more_raw_fields"]
            st.rerun()

    raw_df = rename_raw_df(chart_df)
    if raw_df.empty:
        st.info("Empty")
    else:
        major_cols = [c for c in ["Date", "Open", "Close", "High", "Low", "Volume", "MA5", "MA20", "MACD Hist", "RSI"] if c in raw_df.columns]
        minor_cols = [c for c in ["Amount", "MA10", "MA60", "DIF", "DEA"] if c in raw_df.columns]
        display_cols = major_cols + minor_cols if st.session_state["show_more_raw_fields"] else major_cols
        raw_view = raw_df[display_cols]
        raw_styler = raw_view.style.set_properties(subset=[c for c in ["Date"] if c in raw_view.columns], **{"text-align": "left"})
        numeric_cols = [c for c in raw_view.columns if c != "Date"]
        if numeric_cols:
            raw_styler = raw_styler.set_properties(subset=numeric_cols, **{"text-align": "right"})
        st.dataframe(raw_styler, use_container_width=True, hide_index=True)
    st.download_button(
        "Download Raw Data CSV",
        data=raw_df.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"raw_{title_symbol}.csv",
        mime="text/csv",
        use_container_width=True,
    )
    render_center_alert()


init_state()
if st.session_state["page"] == "home":
    render_home()
else:
    render_analysis()
