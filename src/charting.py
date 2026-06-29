from __future__ import annotations

import json

import pandas as pd
from pyecharts import options as opts
from pyecharts.charts import Bar, Grid, Kline, Line
from pyecharts.commons.utils import JsCode


def _date_list(df: pd.DataFrame) -> list[str]:
    return df["date"].dt.strftime("%Y-%m-%d").tolist()


def _base_axis_opts() -> opts.AxisOpts:
    return opts.AxisOpts(type_="category", axislabel_opts=opts.LabelOpts(interval="auto"))


def _base_zoom_opts() -> list[opts.DataZoomOpts]:
    return [
        opts.DataZoomOpts(type_="inside", xaxis_index=[0], range_start=0, range_end=100, filter_mode="none"),
        opts.DataZoomOpts(type_="slider", xaxis_index=[0], range_start=0, range_end=100, pos_bottom="1.5%", height=16, filter_mode="none"),
    ]


def _attach_panel_updater(
    chart,
    payload: list[dict] | list[float],
    panel_dom_prefix: str,
    fields: list[str],
    formatters: dict[str, str],
    x_values: list[str] | None = None,
) -> None:
    script = f"""
    (function(){{
      const payload = {json.dumps(payload, ensure_ascii=False)};
      const xValues = {json.dumps(x_values or [], ensure_ascii=False)};
      const chartDom = document.getElementById('{chart.chart_id}');
      if (!chartDom) return;
      const setText = (id, val) => {{
        const el = document.getElementById('{panel_dom_prefix}-' + id) || window.parent.document.getElementById('{panel_dom_prefix}-' + id);
        if (el) el.textContent = val;
      }};
      const fmts = {json.dumps(formatters, ensure_ascii=False)};
      const formatValue = (field, value) => {{
        const fmt = fmts[field] || 'n2';
        if (fmt === 'text') return String(value ?? '');
        if (fmt === 'n3') return Number(value || 0).toFixed(3);
        if (fmt === 'n0') return Number(value || 0).toFixed(0);
        if (fmt === 'pct') return Number(value || 0).toFixed(2) + '%';
        if (fmt === 'wan') return Number(value || 0).toFixed(2) + ' (10k)';
        return Number(value || 0).toFixed(2);
      }};
      const toIndex = (axisValue) => {{
        if (typeof axisValue === 'number') return axisValue;
        if (typeof axisValue === 'string') {{
          const hit = xValues.indexOf(axisValue);
          if (hit >= 0) return hit;
          const parsed = Number(axisValue);
          if (!Number.isNaN(parsed)) return parsed;
        }}
        return -1;
      }};
      const extractIndex = (info) => {{
        if (!info) return -1;
        if (typeof info.dataIndex === 'number') return info.dataIndex;
        return toIndex(info.value);
      }};
      const updateByIndex = (idx) => {{
        const safeIdx = Math.max(0, Math.min(payload.length - 1, Number(idx)));
        if (Number.isNaN(safeIdx)) return;
        const item = payload[safeIdx];
        if (item === undefined || item === null) return;
        if (typeof item === 'number') {{
          setText('{fields[0] if fields else "value"}', formatValue('{fields[0] if fields else "value"}', item));
          return;
        }}
        {''.join([f"setText('{f}', formatValue('{f}', item['{f}']));" for f in fields])}
      }};
      const bind = () => {{
        const chartInst = echarts.getInstanceByDom(chartDom);
        if (!chartInst || chartDom.__panelBound) return !!chartInst;
        chartDom.__panelBound = true;
        updateByIndex(payload.length - 1);
        chartInst.on('updateAxisPointer', function(event){{
          const info = event.axesInfo && event.axesInfo[0];
          if (!info) return;
          const idx = extractIndex(info);
          if (idx >= 0) updateByIndex(idx);
        }});
        chartInst.on('mousemove', function(params){{
          if (params && typeof params.dataIndex === 'number') {{
            updateByIndex(params.dataIndex);
            return;
          }}
          if (params && typeof params.name === 'string') {{
            const idx = xValues.indexOf(params.name);
            if (idx >= 0) updateByIndex(idx);
          }}
        }});
        chartInst.on('dataZoom', function(){{
          const opt = chartInst.getOption ? chartInst.getOption() : null;
          if (!opt || !opt.dataZoom || !opt.dataZoom.length) return;
          const dz = opt.dataZoom[0] || {{}};
          const endVal = (typeof dz.endValue === 'number') ? dz.endValue : payload.length - 1;
          updateByIndex(endVal);
        }});
        const zr = chartInst.getZr && chartInst.getZr();
        if (zr && !chartDom.__zrPanelBound) {{
          chartDom.__zrPanelBound = true;
          zr.on('mousemove', function(evt){{
            try {{
              const point = [evt.offsetX, evt.offsetY];
              let dataCoord = null;
              if (typeof chartInst.convertFromPixel === 'function') {{
                try {{
                  dataCoord = chartInst.convertFromPixel({{ xAxisIndex: 0 }}, point);
                }} catch (e) {{
                  dataCoord = chartInst.convertFromPixel({{ seriesIndex: 0 }}, point);
                }}
              }}
              if (Array.isArray(dataCoord) && dataCoord.length > 0) {{
                const idxRaw = dataCoord[0];
                const idx = toIndex(idxRaw);
                if (idx >= 0) updateByIndex(idx);
              }}
            }} catch (e) {{}}
          }});
        }}
        return true;
      }};
      if (!bind()) {{
        let retry = 0;
        const timer = setInterval(function(){{
          retry += 1;
          if (bind() || retry > 40) clearInterval(timer);
        }}, 50);
      }}
    }})();
    """
    chart.add_js_funcs(script)


def build_price_chart(
    df: pd.DataFrame,
    show_ma: bool = True,
    show_boll: bool = True,
    show_signal: bool = True,
    custom_ma_periods: list[int] | None = None,
    boll_std_k: float = 2.0,
    boll_period: int = 20,
    quote_dom_prefix: str = "quote",
    height: str = "580px",
) -> Kline:
    dates = _date_list(df)
    kline_data = df[["open", "close", "low", "high"]].round(2).values.tolist()
    custom_ma_periods = sorted(list({int(x) for x in (custom_ma_periods or []) if int(x) > 0}))
    boll_period = max(2, int(boll_period))
    ma20 = df["close"].rolling(window=20, min_periods=1).mean()
    ma30 = df["close"].rolling(window=30, min_periods=1).mean()
    boll_mid = df["close"].rolling(window=boll_period, min_periods=1).mean()
    boll_std = df["close"].rolling(window=boll_period, min_periods=1).std(ddof=0).fillna(0)
    custom_boll_upper = boll_mid + boll_std_k * boll_std
    custom_boll_lower = boll_mid - boll_std_k * boll_std

    chart = (
        Kline(init_opts=opts.InitOpts(width="100%", height=height))
        .add_xaxis(dates)
        .add_yaxis("", kline_data, itemstyle_opts=opts.ItemStyleOpts(color="#ef232a", color0="#14b143"))
        .set_global_opts(
            legend_opts=opts.LegendOpts(pos_left="-1.2%", pos_top="middle", orient="vertical"),
            xaxis_opts=opts.AxisOpts(
                type_="category",
                axislabel_opts=opts.LabelOpts(interval="auto"),
                axispointer_opts=opts.AxisPointerOpts(is_show=True),
                splitline_opts=opts.SplitLineOpts(is_show=False),
            ),
            yaxis_opts=opts.AxisOpts(
                is_scale=True,
                axispointer_opts=opts.AxisPointerOpts(is_show=True),
                splitline_opts=opts.SplitLineOpts(is_show=True, linestyle_opts=opts.LineStyleOpts(opacity=0.22, type_="dashed", color="#d1d5db")),
            ),
            tooltip_opts=opts.TooltipOpts(is_show=False),
            axispointer_opts=opts.AxisPointerOpts(
                is_show=True,
                type_="cross",
                linestyle_opts=opts.LineStyleOpts(type_="dashed", color="#94a3b8", width=1),
            ),
            datazoom_opts=_base_zoom_opts(),
        )
    )

    if show_ma:
        ma_line = Line().add_xaxis(dates)
        ma_defs = [
            ("MA5", df["MA5"], "#7c3aed"),
            ("MA20", ma20, "#7c2d12"),
        ]
        for ma_name, series, color in ma_defs:
            ma_line.add_yaxis(
                ma_name,
                series.round(2).tolist(),
                is_symbol_show=False,
                label_opts=opts.LabelOpts(is_show=False),
                linestyle_opts=opts.LineStyleOpts(color=color, width=1.6),
                itemstyle_opts=opts.ItemStyleOpts(color=color),
            )
        for period in custom_ma_periods:
            series = df["close"].rolling(window=period, min_periods=1).mean()
            custom_palette = ["#334155", "#9333ea", "#0f766e", "#ca8a04", "#be123c", "#1d4ed8"]
            color = custom_palette[(period + len(custom_ma_periods)) % len(custom_palette)]
            ma_line.add_yaxis(
                f"*MA_{period}",
                series.round(2).tolist(),
                is_symbol_show=False,
                label_opts=opts.LabelOpts(is_show=False),
                linestyle_opts=opts.LineStyleOpts(color=color, width=1.2),
                itemstyle_opts=opts.ItemStyleOpts(color=color),
            )
        chart.overlap(ma_line)

    if show_boll:
        boll = (
            Line()
            .add_xaxis(dates)
            .add_yaxis(
                "BOLL_UPPER",
                custom_boll_upper.round(2).tolist(),
                is_symbol_show=False,
                label_opts=opts.LabelOpts(is_show=False),
                linestyle_opts=opts.LineStyleOpts(color="#1e3a8a", width=1.2),
            )
            .add_yaxis(
                "BOLL_MID",
                boll_mid.round(2).tolist(),
                is_symbol_show=False,
                label_opts=opts.LabelOpts(is_show=False),
                linestyle_opts=opts.LineStyleOpts(color="#1d4ed8", width=1.5),
            )
            .add_yaxis(
                "BOLL_LOWER",
                custom_boll_lower.round(2).tolist(),
                is_symbol_show=False,
                label_opts=opts.LabelOpts(is_show=False),
                linestyle_opts=opts.LineStyleOpts(color="#1e40af", width=1.2),
            )
        )
        chart.overlap(boll)

    if show_signal and "signal" in df.columns:
        buy_points = [float(v) if s == 1 else None for v, s in zip(df["close"], df["signal"])]
        sell_points = [float(v) if s == -1 else None for v, s in zip(df["close"], df["signal"])]
        signal_line = (
            Line()
            .add_xaxis(dates)
            .add_yaxis(
                "Buy Signal",
                buy_points,
                is_symbol_show=True,
                symbol="triangle",
                symbol_size=11,
                label_opts=opts.LabelOpts(is_show=False),
                itemstyle_opts=opts.ItemStyleOpts(color="#f59e0b"),
            )
            .add_yaxis(
                "Sell Signal",
                sell_points,
                is_symbol_show=True,
                symbol="triangle",
                symbol_size=11,
                label_opts=opts.LabelOpts(is_show=False),
                itemstyle_opts=opts.ItemStyleOpts(color="#7c3aed"),
            )
        )
        chart.overlap(signal_line)

    payload = []
    for idx, row in df.reset_index(drop=True).iterrows():
        prev_close = float(df["close"].iloc[idx - 1]) if idx > 0 else float(row["close"])
        close_value = float(row["close"])
        diff = close_value - prev_close
        pct = (diff / prev_close * 100) if prev_close else 0.0
        payload.append(
            {
                "date": row["date"].strftime("%Y-%m-%d"),
                "open": float(row["open"]),
                "high": float(row["high"]),
                "low": float(row["low"]),
                "close": close_value,
                "diff": diff,
                "pct": pct,
                "ma5": float(row.get("MA5", 0.0)),
                "ma10": float(row.get("MA10", 0.0)),
                "ma20": float(ma20.iloc[idx]),
                "ma30": float(ma30.iloc[idx]),
                "bollup": float(custom_boll_upper.iloc[idx]),
                "bollmid": float(boll_mid.iloc[idx]),
                "bolllow": float(custom_boll_lower.iloc[idx]),
            }
        )
    _attach_panel_updater(
        chart=chart,
        payload=payload,
        panel_dom_prefix=quote_dom_prefix,
        fields=["date", "open", "high", "low", "close", "diff", "pct", "ma5", "ma20", "bollup", "bollmid", "bolllow"],
        formatters={"date": "text", "open": "n2", "high": "n2", "low": "n2", "close": "n2", "diff": "n2", "pct": "pct", "ma5": "n2", "ma20": "n2", "bollup": "n2", "bollmid": "n2", "bolllow": "n2"},
        x_values=dates,
    )
    color_script = f"""
    (function(){{
      const payload = {json.dumps(payload, ensure_ascii=False)};
      const xValues = {json.dumps(dates, ensure_ascii=False)};
      const chartDom = document.getElementById('{chart.chart_id}');
      const chartInst = echarts.getInstanceByDom(chartDom);
      if (!chartInst || chartDom.__priceColorBound) return;
      chartDom.__priceColorBound = true;
      const setColor = (id, c) => {{
        const el = document.getElementById('{quote_dom_prefix}-' + id) || window.parent.document.getElementById('{quote_dom_prefix}-' + id);
        if (el) el.style.color = c;
      }};
      const updateColor = (idx) => {{
        const safeIdx = Math.max(0, Math.min(payload.length - 1, Number(idx)));
        if (Number.isNaN(safeIdx)) return;
        const item = payload[safeIdx];
        if (!item) return;
        const ref = item.close - item.diff;
        const colorByRef = (v) => Number(v) >= Number(ref) ? '#d62828' : '#0a8f39';
        setColor('open', colorByRef(item.open));
        setColor('high', colorByRef(item.high));
        setColor('low', colorByRef(item.low));
        setColor('close', colorByRef(item.close));
        const c = item.diff >= 0 ? '#d62828' : '#0a8f39';
        setColor('diff', c);
        setColor('pct', c);
        setColor('date', '#111111');
      }};
      updateColor(payload.length - 1);
      chartInst.on('updateAxisPointer', function(event){{
        const info = event.axesInfo && event.axesInfo[0];
        if (!info) return;
        let idx = -1;
        if (typeof info.value === 'number') idx = info.value;
        else if (typeof info.value === 'string') idx = xValues.indexOf(info.value);
        if (idx >= 0) updateColor(idx);
      }});
    }})();
    """
    chart.add_js_funcs(color_script)
    chart.add_js_funcs(
        f"""
        (function(){{
          const chartDom = document.getElementById('{chart.chart_id}');
          if (!chartDom) return;
          const apply = () => {{
            const chartInst = echarts.getInstanceByDom(chartDom);
            if (!chartInst) return false;
            chartInst.dispatchAction({{type:'legendUnSelect', name:'BOLL_MID'}});
            return true;
          }};
          if (!chartDom.__legendInitDone) {{
            chartDom.__legendInitDone = true;
            if (!apply()) {{
              let retry = 0;
              const timer = setInterval(function(){{
                retry += 1;
                if (apply() || retry > 40) clearInterval(timer);
              }}, 50);
            }}
          }}
        }})();
        """
    )
    return chart


def build_volume_chart(df: pd.DataFrame, panel_dom_prefix: str = "volpanel", height: str = "260px") -> Bar:
    dates = _date_list(df)
    vol_wan = (df["volume"].fillna(0) / 10000.0).tolist()
    up_flags = (df["close"] >= df["open"]).tolist()
    chart = (
        Bar(init_opts=opts.InitOpts(width="100%", height=height))
        .add_xaxis(dates)
        .add_yaxis(
            "Volume",
            [round(v, 2) for v in vol_wan],
            label_opts=opts.LabelOpts(is_show=False),
            itemstyle_opts=opts.ItemStyleOpts(
                color=JsCode(
                    """
                    function(params){
                      const up = window.__volUpFlags && window.__volUpFlags[params.dataIndex];
                      return up ? '#d62828' : '#0a8f39';
                    }
                    """
                )
            ),
        )
        .set_global_opts(
            legend_opts=opts.LegendOpts(is_show=False),
            xaxis_opts=opts.AxisOpts(
                type_="category",
                axislabel_opts=opts.LabelOpts(interval="auto"),
                splitline_opts=opts.SplitLineOpts(is_show=False),
                axispointer_opts=opts.AxisPointerOpts(is_show=True, is_snap=True),
            ),
            yaxis_opts=opts.AxisOpts(
                axispointer_opts=opts.AxisPointerOpts(is_show=True, is_snap=True),
                axislabel_opts=opts.LabelOpts(formatter="{value} (10k)"),
                splitline_opts=opts.SplitLineOpts(is_show=True, linestyle_opts=opts.LineStyleOpts(opacity=0.22, type_="dashed", color="#d1d5db")),
            ),
            tooltip_opts=opts.TooltipOpts(is_show=False),
            datazoom_opts=_base_zoom_opts(),
            axispointer_opts=opts.AxisPointerOpts(
                is_show=True,
                type_="cross",
                is_snap=True,
                linestyle_opts=opts.LineStyleOpts(type_="dashed", color="#94a3b8", width=1),
            ),
        )
    )
    chart.add_js_funcs(f"window.__volUpFlags={json.dumps(up_flags, ensure_ascii=False)};")
    payload = []
    for v, a, t in zip(
        vol_wan,
        (df["amount"].fillna(0) / 100000000.0).tolist() if "amount" in df.columns else [0.0] * len(df),
        df["turnover"].fillna(0).tolist() if "turnover" in df.columns else [0.0] * len(df),
    ):
        payload.append({"volume": float(v), "amount": float(a), "turnover": float(t)})
    _attach_panel_updater(
        chart,
        payload,
        panel_dom_prefix,
        ["volume", "amount", "turnover"],
        {"volume": "wan", "amount": "n2", "turnover": "pct"},
        x_values=dates,
    )
    chart.add_js_funcs(
        f"""
        (function(){{
          const chartDom = document.getElementById('{chart.chart_id}');
          if (!chartDom) return;
          const bind = () => {{
            const chartInst = echarts.getInstanceByDom(chartDom);
            if (!chartInst || chartDom.__volPointerBound) return !!chartInst;
            chartDom.__volPointerBound = true;
            chartInst.on('updateAxisPointer', function(event){{
              const info = event.axesInfo && event.axesInfo[0];
              if (!info) return;
              const idx = (typeof info.dataIndex === 'number') ? info.dataIndex : info.value;
              const i = Number(idx);
              if (Number.isNaN(i)) return;
              chartInst.dispatchAction({{
                type: 'showTip',
                seriesIndex: 0,
                dataIndex: Math.max(0, Math.min({len(vol_wan)} - 1, i))
              }});
            }});
            return true;
          }};
          if (!bind()) {{
            let retry = 0;
            const timer = setInterval(function(){{
              retry += 1;
              if (bind() || retry > 40) clearInterval(timer);
            }}, 50);
          }}
        }})();
        """
    )
    return chart


def build_macd_chart(df: pd.DataFrame, panel_dom_prefix: str = "macdpanel", height: str = "320px") -> Bar:
    dates = _date_list(df)
    bar = (
        Bar(init_opts=opts.InitOpts(width="100%", height=height))
        .add_xaxis(dates)
        .add_yaxis(
            "MACD Hist",
            df["MACD_HIST"].round(3).tolist(),
            label_opts=opts.LabelOpts(is_show=False),
            itemstyle_opts=opts.ItemStyleOpts(
                color=JsCode(
                    """
                    function(params){
                      return params.value >= 0 ? '#d62828' : '#0a8f39';
                    }
                    """
                )
            ),
        )
        .set_global_opts(
            legend_opts=opts.LegendOpts(pos_left="1.5%", pos_top="middle", orient="vertical"),
            xaxis_opts=opts.AxisOpts(
                type_="category",
                axislabel_opts=opts.LabelOpts(interval="auto"),
                splitline_opts=opts.SplitLineOpts(is_show=False),
                axispointer_opts=opts.AxisPointerOpts(is_show=True),
            ),
            yaxis_opts=opts.AxisOpts(
                axispointer_opts=opts.AxisPointerOpts(is_show=True),
                splitline_opts=opts.SplitLineOpts(is_show=True, linestyle_opts=opts.LineStyleOpts(opacity=0.22, type_="dashed", color="#d1d5db")),
            ),
            datazoom_opts=_base_zoom_opts(),
            tooltip_opts=opts.TooltipOpts(is_show=False),
            axispointer_opts=opts.AxisPointerOpts(
                is_show=True,
                type_="cross",
                linestyle_opts=opts.LineStyleOpts(type_="dashed", color="#94a3b8", width=1),
            ),
        )
    )
    line = (
        Line()
        .add_xaxis(dates)
        .add_yaxis("DIF", df["DIF"].round(3).tolist(), is_symbol_show=False, label_opts=opts.LabelOpts(is_show=False), linestyle_opts=opts.LineStyleOpts(color="#2563eb", width=1.2))
        .add_yaxis("DEA", df["DEA"].round(3).tolist(), is_symbol_show=False, label_opts=opts.LabelOpts(is_show=False), linestyle_opts=opts.LineStyleOpts(color="#ea580c", width=1.2))
    )
    chart = bar.overlap(line)
    payload = [{"dif": float(a), "dea": float(b), "hist": float(c)} for a, b, c in zip(df["DIF"].fillna(0), df["DEA"].fillna(0), df["MACD_HIST"].fillna(0))]
    _attach_panel_updater(chart, payload, panel_dom_prefix, ["dif", "dea", "hist"], {"dif": "n3", "dea": "n3", "hist": "n3"}, x_values=dates)
    chart.add_js_funcs(
        f"""
        (function(){{
          const chartDom = document.getElementById('{chart.chart_id}');
          if (!chartDom) return;
          const bind = () => {{
            const chartInst = echarts.getInstanceByDom(chartDom);
            if (!chartInst || chartDom.__macdLegendBound) return !!chartInst;
            chartDom.__macdLegendBound = true;
            chartInst.setOption({{
              legend: [{{
                icon: 'none',
                data: ['DIF', 'DEA', 'MACD Hist'],
                formatter: function(name) {{
                  if (name === 'MACD Hist') return '{{rg| }} MACD Hist';
                  return name;
                }},
                textStyle: {{
                  rich: {{
                    rg: {{
                      width: 14,
                      height: 10,
                      borderRadius: 1,
                      backgroundColor: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
                        {{ offset: 0, color: '#d62828' }},
                        {{ offset: 0.5, color: '#d62828' }},
                        {{ offset: 0.5, color: '#0a8f39' }},
                        {{ offset: 1, color: '#0a8f39' }}
                      ])
                    }}
                  }}
                }}
              }}]
            }}, false);
            return true;
          }};
          if (!bind()) {{
            let retry = 0;
            const timer = setInterval(function(){{
              retry += 1;
              if (bind() || retry > 40) clearInterval(timer);
            }}, 50);
          }}
        }})();
        """
    )
    return chart


def build_rsi_chart(df: pd.DataFrame, panel_dom_prefix: str = "rsipanel", height: str = "320px") -> Line:
    dates = _date_list(df)
    chart = (
        Line(init_opts=opts.InitOpts(width="100%", height=height))
        .add_xaxis(dates)
        .add_yaxis(
            "RSI",
            df["RSI"].round(2).tolist(),
            is_symbol_show=False,
            label_opts=opts.LabelOpts(is_show=False),
            linestyle_opts=opts.LineStyleOpts(color="#7c3aed", width=1.8),
        )
        .add_yaxis("Overbought (70)", [70] * len(df), is_symbol_show=False, label_opts=opts.LabelOpts(is_show=False), linestyle_opts=opts.LineStyleOpts(type_="dashed", color="#dc2626"))
        .add_yaxis("Oversold (30)", [30] * len(df), is_symbol_show=False, label_opts=opts.LabelOpts(is_show=False), linestyle_opts=opts.LineStyleOpts(type_="dashed", color="#16a34a"))
        .set_global_opts(
            legend_opts=opts.LegendOpts(pos_left="1.5%", pos_top="middle", orient="vertical"),
            xaxis_opts=opts.AxisOpts(
                type_="category",
                axislabel_opts=opts.LabelOpts(interval="auto"),
                splitline_opts=opts.SplitLineOpts(is_show=False),
                axispointer_opts=opts.AxisPointerOpts(is_show=True),
            ),
            yaxis_opts=opts.AxisOpts(
                min_=-20,
                max_=120,
                axispointer_opts=opts.AxisPointerOpts(is_show=True),
                splitline_opts=opts.SplitLineOpts(is_show=True, linestyle_opts=opts.LineStyleOpts(opacity=0.22, type_="dashed", color="#d1d5db")),
            ),
            datazoom_opts=_base_zoom_opts(),
            tooltip_opts=opts.TooltipOpts(is_show=False),
            axispointer_opts=opts.AxisPointerOpts(
                is_show=True,
                type_="cross",
                linestyle_opts=opts.LineStyleOpts(type_="dashed", color="#94a3b8", width=1),
            ),
        )
    )
    payload = [float(x) for x in df["RSI"].fillna(0)]
    _attach_panel_updater(chart, payload, panel_dom_prefix, ["value"], {"value": "n2"}, x_values=dates)
    status_script = f"""
    (function(){{
      const payload = {json.dumps(payload, ensure_ascii=False)};
      const xValues = {json.dumps(dates, ensure_ascii=False)};
      const chartDom = document.getElementById('{chart.chart_id}');
      if (!chartDom) return;
      const setText = (id,val) => {{
        const el = document.getElementById('{panel_dom_prefix}-'+id) || window.parent.document.getElementById('{panel_dom_prefix}-'+id);
        if (el) el.textContent = val;
      }};
      const updateByIndex = (idx) => {{
        const safeIdx = Math.max(0, Math.min(payload.length - 1, Number(idx)));
        if (Number.isNaN(safeIdx)) return;
        const v = payload[safeIdx];
        if (v === undefined) return;
        const status = v >= 70 ? 'Overbought' : (v <= 30 ? 'Oversold' : 'Neutral');
        setText('status', status);
      }};
      const bind = () => {{
        const chartInst = echarts.getInstanceByDom(chartDom);
        if (!chartInst || chartDom.__rsiStatusBound) return !!chartInst;
        chartDom.__rsiStatusBound = true;
        updateByIndex(payload.length - 1);
        chartInst.on('updateAxisPointer', function(event){{
          const info = event.axesInfo && event.axesInfo[0];
          if (!info) return;
          let idx = -1;
          if (typeof info.dataIndex === 'number') idx = info.dataIndex;
          else if (typeof info.value === 'number') idx = info.value;
          else if (typeof info.value === 'string') idx = xValues.indexOf(info.value);
          if (idx >= 0) updateByIndex(idx);
        }});
        chartInst.on('mousemove', function(params){{
          if (params && typeof params.dataIndex === 'number') {{
            updateByIndex(params.dataIndex);
            return;
          }}
          if (params && typeof params.name === 'string') {{
            const idx = xValues.indexOf(params.name);
            if (idx >= 0) updateByIndex(idx);
          }}
        }});
        const zr = chartInst.getZr && chartInst.getZr();
        if (zr && !chartDom.__zrRsiStatusBound) {{
          chartDom.__zrRsiStatusBound = true;
          zr.on('mousemove', function(evt){{
            try {{
              const point = [evt.offsetX, evt.offsetY];
              let dataCoord = null;
              if (typeof chartInst.convertFromPixel === 'function') {{
                try {{
                  dataCoord = chartInst.convertFromPixel({{ xAxisIndex: 0 }}, point);
                }} catch (e) {{
                  dataCoord = chartInst.convertFromPixel({{ seriesIndex: 0 }}, point);
                }}
              }}
              if (Array.isArray(dataCoord) && dataCoord.length > 0) {{
                const raw = dataCoord[0];
                let idx = -1;
                if (typeof raw === 'number') idx = raw;
                else if (typeof raw === 'string') idx = xValues.indexOf(raw);
                if (idx >= 0) updateByIndex(idx);
              }}
            }} catch (e) {{}}
          }});
        }}
        return true;
      }};
      if (!bind()) {{
        let retry = 0;
        const timer = setInterval(function(){{
          retry += 1;
          if (bind() || retry > 40) clearInterval(timer);
        }}, 50);
      }}
    }})();
    """
    chart.add_js_funcs(status_script)
    return chart


def build_kdj_chart(df: pd.DataFrame, panel_dom_prefix: str = "kdjpanel", height: str = "320px") -> Line:
    dates = _date_list(df)
    chart = (
        Line(init_opts=opts.InitOpts(width="100%", height=height))
        .add_xaxis(dates)
        .add_yaxis("K", df["K"].round(2).tolist(), is_symbol_show=False, label_opts=opts.LabelOpts(is_show=False), linestyle_opts=opts.LineStyleOpts(color="#2563eb", width=1.6))
        .add_yaxis("D", df["D"].round(2).tolist(), is_symbol_show=False, label_opts=opts.LabelOpts(is_show=False), linestyle_opts=opts.LineStyleOpts(color="#ea580c", width=1.6))
        .add_yaxis("J", df["J"].round(2).tolist(), is_symbol_show=False, label_opts=opts.LabelOpts(is_show=False), linestyle_opts=opts.LineStyleOpts(color="#94a3b8", width=1.4, opacity=0.6))
        .add_yaxis("Ref 80", [80] * len(df), is_symbol_show=False, label_opts=opts.LabelOpts(is_show=False), linestyle_opts=opts.LineStyleOpts(type_="dashed", color="#9ca3af"))
        .add_yaxis("Ref 20", [20] * len(df), is_symbol_show=False, label_opts=opts.LabelOpts(is_show=False), linestyle_opts=opts.LineStyleOpts(type_="dashed", color="#9ca3af"))
        .set_global_opts(
            legend_opts=opts.LegendOpts(pos_left="1.5%", pos_top="middle", orient="vertical"),
            xaxis_opts=opts.AxisOpts(
                type_="category",
                axislabel_opts=opts.LabelOpts(interval="auto"),
                splitline_opts=opts.SplitLineOpts(is_show=False),
                axispointer_opts=opts.AxisPointerOpts(is_show=True),
            ),
            yaxis_opts=opts.AxisOpts(
                min_=-20,
                max_=120,
                axispointer_opts=opts.AxisPointerOpts(is_show=True),
                splitline_opts=opts.SplitLineOpts(is_show=True, linestyle_opts=opts.LineStyleOpts(opacity=0.22, type_="dashed", color="#d1d5db")),
            ),
            datazoom_opts=_base_zoom_opts(),
            tooltip_opts=opts.TooltipOpts(is_show=False),
            axispointer_opts=opts.AxisPointerOpts(
                is_show=True,
                type_="cross",
                linestyle_opts=opts.LineStyleOpts(type_="dashed", color="#94a3b8", width=1),
            ),
        )
    )
    payload = [{"k": float(a), "d": float(b), "j": float(c)} for a, b, c in zip(df["K"].fillna(0), df["D"].fillna(0), df["J"].fillna(0))]
    _attach_panel_updater(chart, payload, panel_dom_prefix, ["k", "d", "j"], {"k": "n2", "d": "n2", "j": "n2"}, x_values=dates)
    chart.add_js_funcs(
        f"""
        (function(){{
          const chartDom = document.getElementById('{chart.chart_id}');
          if (!chartDom) return;
          const apply = () => {{
            const chartInst = echarts.getInstanceByDom(chartDom);
            if (!chartInst) return false;
            chartInst.dispatchAction({{type:'legendUnSelect', name:'J'}});
            return true;
          }};
          if (!chartDom.__legendInitDone) {{
            chartDom.__legendInitDone = true;
            if (!apply()) {{
              let retry = 0;
              const timer = setInterval(function(){{
                retry += 1;
                if (apply() || retry > 40) clearInterval(timer);
              }}, 50);
            }}
          }}
        }})();
        """
    )
    return chart


def build_linked_chart(
    df: pd.DataFrame,
    show_ma: bool,
    show_boll: bool,
    show_signal: bool,
    show_macd: bool,
    show_rsi: bool,
    show_kdj: bool,
    custom_ma_periods: list[int] | None = None,
    boll_std_k: float = 2.0,
    boll_period: int = 20,
    quote_dom_prefix: str = "quote",
    height: str = "980px",
) -> Grid:
    dates = _date_list(df)
    custom_ma_periods = sorted(list({int(x) for x in (custom_ma_periods or []) if int(x) > 0}))
    boll_period = max(2, int(boll_period))
    ma20 = df["close"].rolling(window=20, min_periods=1).mean()
    ma30 = df["close"].rolling(window=30, min_periods=1).mean()
    boll_mid = df["close"].rolling(window=boll_period, min_periods=1).mean()
    boll_std = df["close"].rolling(window=boll_period, min_periods=1).std(ddof=0).fillna(0)
    boll_upper = boll_mid + boll_std_k * boll_std
    boll_lower = boll_mid - boll_std_k * boll_std
    kline_data = df[["open", "close", "low", "high"]].round(2).values.tolist()

    panel_keys = ["kline", "volume"]
    if show_macd:
        panel_keys.append("macd")
    if show_rsi:
        panel_keys.append("rsi")
    if show_kdj:
        panel_keys.append("kdj")

    weights = {"kline": 3.2, "volume": 1.25, "macd": 1.25, "rsi": 1.25, "kdj": 1.25}
    top_start = 5.0
    bottom_margin = 11.5
    gap = 2.2
    available = 100.0 - top_start - bottom_margin - gap * (len(panel_keys) - 1)
    total_weight = sum(weights[k] for k in panel_keys)
    layout = {}
    top = top_start
    for key in panel_keys:
        h = max(8.0, available * (weights[key] / total_weight))
        layout[key] = {"top": top, "height": h}
        top += h + gap
    slider_top = 100.0 - bottom_margin + 1.2

    axis_map = {k: i for i, k in enumerate(panel_keys)}
    x_all = [axis_map[k] for k in panel_keys]
    last_idx = x_all[-1]

    kline = (
        Kline()
        .add_xaxis(dates)
        .add_yaxis(
            "K-Line",
            kline_data,
            xaxis_index=axis_map["kline"],
            yaxis_index=axis_map["kline"],
            itemstyle_opts=opts.ItemStyleOpts(color="#ef232a", color0="#14b143"),
            markpoint_opts=opts.MarkPointOpts(
                data=[
                    opts.MarkPointItem(type_="max", value_dim="highest", name="Period High"),
                    opts.MarkPointItem(type_="min", value_dim="lowest", name="Period Low"),
                ],
                label_opts=opts.LabelOpts(formatter="{c}"),
            ),
        )
        .set_global_opts(
            legend_opts=opts.LegendOpts(pos_left="2%", pos_top="middle", orient="vertical"),
            xaxis_opts=opts.AxisOpts(type_="category", grid_index=axis_map["kline"], axislabel_opts=opts.LabelOpts(is_show=False)),
            yaxis_opts=opts.AxisOpts(grid_index=axis_map["kline"], is_scale=True),
            tooltip_opts=opts.TooltipOpts(trigger="axis"),
            axispointer_opts=opts.AxisPointerOpts(is_show=True, type_="cross", link=[{"xAxisIndex": "all"}]),
            datazoom_opts=[
                opts.DataZoomOpts(type_="inside", xaxis_index=x_all, range_start=70, range_end=100, filter_mode="none"),
                opts.DataZoomOpts(type_="slider", xaxis_index=x_all, range_start=70, range_end=100, filter_mode="none", pos_top=f"{slider_top}%"),
            ],
        )
    )

    if show_ma:
        ma_line = Line().add_xaxis(dates)
        for name, series, color in [("MA5", df["MA5"], "#7c3aed"), ("MA20", ma20, "#7c2d12")]:
            ma_line.add_yaxis(
                name,
                series.round(2).tolist(),
                xaxis_index=axis_map["kline"],
                yaxis_index=axis_map["kline"],
                is_symbol_show=False,
                label_opts=opts.LabelOpts(is_show=False),
                linestyle_opts=opts.LineStyleOpts(color=color, width=1.6),
            )
        palette = ["#334155", "#9333ea", "#0f766e", "#ca8a04", "#be123c", "#1d4ed8"]
        for i, period in enumerate(custom_ma_periods):
            series = df["close"].rolling(window=period, min_periods=1).mean()
            ma_line.add_yaxis(
                f"*MA_{period}",
                series.round(2).tolist(),
                xaxis_index=axis_map["kline"],
                yaxis_index=axis_map["kline"],
                is_symbol_show=False,
                label_opts=opts.LabelOpts(is_show=False),
                linestyle_opts=opts.LineStyleOpts(color=palette[i % len(palette)], width=1.2),
            )
        kline.overlap(ma_line)

    if show_boll:
        boll = (
            Line()
            .add_xaxis(dates)
            .add_yaxis("BOLL_UPPER", boll_upper.round(2).tolist(), xaxis_index=axis_map["kline"], yaxis_index=axis_map["kline"], is_symbol_show=False, label_opts=opts.LabelOpts(is_show=False))
            .add_yaxis("BOLL_MID", boll_mid.round(2).tolist(), xaxis_index=axis_map["kline"], yaxis_index=axis_map["kline"], is_symbol_show=False, label_opts=opts.LabelOpts(is_show=False))
            .add_yaxis("BOLL_LOWER", boll_lower.round(2).tolist(), xaxis_index=axis_map["kline"], yaxis_index=axis_map["kline"], is_symbol_show=False, label_opts=opts.LabelOpts(is_show=False))
        )
        kline.overlap(boll)

    if show_signal and "signal" in df.columns:
        buy_points = [float(v) if s == 1 else None for v, s in zip(df["close"], df["signal"])]
        sell_points = [float(v) if s == -1 else None for v, s in zip(df["close"], df["signal"])]
        sig = (
            Line()
            .add_xaxis(dates)
            .add_yaxis("Buy Signal", buy_points, xaxis_index=axis_map["kline"], yaxis_index=axis_map["kline"], is_symbol_show=True, symbol="triangle", symbol_size=11, label_opts=opts.LabelOpts(is_show=False), itemstyle_opts=opts.ItemStyleOpts(color="#f59e0b"))
            .add_yaxis("Sell Signal", sell_points, xaxis_index=axis_map["kline"], yaxis_index=axis_map["kline"], is_symbol_show=True, symbol="triangle", symbol_size=11, label_opts=opts.LabelOpts(is_show=False), itemstyle_opts=opts.ItemStyleOpts(color="#7c3aed"))
        )
        kline.overlap(sig)

    vol_wan = (df["volume"].fillna(0) / 10000.0).tolist()
    up_flags = (df["close"] >= df["open"]).tolist()
    volume = (
        Bar()
        .add_xaxis(dates)
        .add_yaxis(
            "Volume",
            [round(v, 2) for v in vol_wan],
            xaxis_index=axis_map["volume"],
            yaxis_index=axis_map["volume"],
            label_opts=opts.LabelOpts(is_show=False),
            itemstyle_opts=opts.ItemStyleOpts(
                color=JsCode("function(p){const up=window.__linkedVolUpFlags&&window.__linkedVolUpFlags[p.dataIndex];return up?'#d62828':'#0a8f39';}")
            ),
        )
        .set_global_opts(
            legend_opts=opts.LegendOpts(is_show=False),
            xaxis_opts=opts.AxisOpts(type_="category", grid_index=axis_map["volume"], axislabel_opts=opts.LabelOpts(is_show=axis_map["volume"] == last_idx)),
            yaxis_opts=opts.AxisOpts(grid_index=axis_map["volume"], axislabel_opts=opts.LabelOpts(formatter="{value} (10k)")),
            tooltip_opts=opts.TooltipOpts(trigger="axis"),
            axispointer_opts=opts.AxisPointerOpts(is_show=True, type_="line", link=[{"xAxisIndex": "all"}]),
        )
    )

    macd_chart = None
    if show_macd:
        idx = axis_map["macd"]
        macd_chart = (
            Bar()
            .add_xaxis(dates)
            .add_yaxis(
                "MACD Hist",
                df["MACD_HIST"].round(3).tolist(),
                xaxis_index=idx,
                yaxis_index=idx,
                label_opts=opts.LabelOpts(is_show=False),
                itemstyle_opts=opts.ItemStyleOpts(color=JsCode("function(p){return p.value>=0?'#d62828':'#0a8f39';}")),
            )
            .set_global_opts(
                legend_opts=opts.LegendOpts(pos_left="2%", pos_top="middle", orient="vertical"),
                xaxis_opts=opts.AxisOpts(type_="category", grid_index=idx, axislabel_opts=opts.LabelOpts(is_show=idx == last_idx)),
                yaxis_opts=opts.AxisOpts(grid_index=idx),
                tooltip_opts=opts.TooltipOpts(trigger="axis"),
                axispointer_opts=opts.AxisPointerOpts(is_show=True, type_="line", link=[{"xAxisIndex": "all"}]),
            )
        )
        macd_line = (
            Line()
            .add_xaxis(dates)
            .add_yaxis("DIF", df["DIF"].round(3).tolist(), xaxis_index=idx, yaxis_index=idx, is_symbol_show=False, label_opts=opts.LabelOpts(is_show=False), linestyle_opts=opts.LineStyleOpts(color="#2563eb", width=1.2))
            .add_yaxis("DEA", df["DEA"].round(3).tolist(), xaxis_index=idx, yaxis_index=idx, is_symbol_show=False, label_opts=opts.LabelOpts(is_show=False), linestyle_opts=opts.LineStyleOpts(color="#ea580c", width=1.2))
            .add_yaxis("Zero Axis", [0] * len(df), xaxis_index=idx, yaxis_index=idx, is_symbol_show=False, label_opts=opts.LabelOpts(is_show=False), linestyle_opts=opts.LineStyleOpts(type_="dashed", color="#9ca3af", width=1.1))
        )
        macd_chart = macd_chart.overlap(macd_line)

    rsi_chart = None
    if show_rsi:
        idx = axis_map["rsi"]
        rsi_chart = (
            Line()
            .add_xaxis(dates)
            .add_yaxis("RSI", df["RSI"].round(2).tolist(), xaxis_index=idx, yaxis_index=idx, is_symbol_show=False, label_opts=opts.LabelOpts(is_show=False), linestyle_opts=opts.LineStyleOpts(color="#7c3aed", width=1.8))
            .add_yaxis("Overbought (70)", [70] * len(df), xaxis_index=idx, yaxis_index=idx, is_symbol_show=False, label_opts=opts.LabelOpts(is_show=False), linestyle_opts=opts.LineStyleOpts(type_="dashed", color="#dc2626"))
            .add_yaxis("Oversold (30)", [30] * len(df), xaxis_index=idx, yaxis_index=idx, is_symbol_show=False, label_opts=opts.LabelOpts(is_show=False), linestyle_opts=opts.LineStyleOpts(type_="dashed", color="#16a34a"))
            .set_global_opts(
                legend_opts=opts.LegendOpts(pos_left="2%", pos_top="middle", orient="vertical"),
                xaxis_opts=opts.AxisOpts(type_="category", grid_index=idx, axislabel_opts=opts.LabelOpts(is_show=idx == last_idx)),
                yaxis_opts=opts.AxisOpts(grid_index=idx, min_=-20, max_=120),
                tooltip_opts=opts.TooltipOpts(trigger="axis"),
                axispointer_opts=opts.AxisPointerOpts(is_show=True, type_="line", link=[{"xAxisIndex": "all"}]),
            )
        )

    kdj_chart = None
    if show_kdj:
        idx = axis_map["kdj"]
        kdj_chart = (
            Line()
            .add_xaxis(dates)
            .add_yaxis("K", df["K"].round(2).tolist(), xaxis_index=idx, yaxis_index=idx, is_symbol_show=False, label_opts=opts.LabelOpts(is_show=False), linestyle_opts=opts.LineStyleOpts(color="#2563eb", width=1.6))
            .add_yaxis("D", df["D"].round(2).tolist(), xaxis_index=idx, yaxis_index=idx, is_symbol_show=False, label_opts=opts.LabelOpts(is_show=False), linestyle_opts=opts.LineStyleOpts(color="#ea580c", width=1.6))
            .add_yaxis("J", df["J"].round(2).tolist(), xaxis_index=idx, yaxis_index=idx, is_symbol_show=False, label_opts=opts.LabelOpts(is_show=False), linestyle_opts=opts.LineStyleOpts(color="#94a3b8", width=1.4, opacity=0.6))
            .add_yaxis("Ref 80", [80] * len(df), xaxis_index=idx, yaxis_index=idx, is_symbol_show=False, label_opts=opts.LabelOpts(is_show=False), linestyle_opts=opts.LineStyleOpts(type_="dashed", color="#9ca3af"))
            .add_yaxis("Ref 20", [20] * len(df), xaxis_index=idx, yaxis_index=idx, is_symbol_show=False, label_opts=opts.LabelOpts(is_show=False), linestyle_opts=opts.LineStyleOpts(type_="dashed", color="#9ca3af"))
            .set_global_opts(
                legend_opts=opts.LegendOpts(pos_left="2%", pos_top="middle", orient="vertical"),
                xaxis_opts=opts.AxisOpts(type_="category", grid_index=idx, axislabel_opts=opts.LabelOpts(is_show=idx == last_idx)),
                yaxis_opts=opts.AxisOpts(grid_index=idx, min_=0, max_=100),
                tooltip_opts=opts.TooltipOpts(trigger="axis"),
                axispointer_opts=opts.AxisPointerOpts(is_show=True, type_="line", link=[{"xAxisIndex": "all"}]),
            )
        )

    grid = Grid(init_opts=opts.InitOpts(width="100%", height=height))
    left = "120"
    right = "24"
    grid.add(kline, grid_opts=opts.GridOpts(pos_left=left, pos_right=right, pos_top=f"{layout['kline']['top']}%", height=f"{layout['kline']['height']}%"))
    grid.add(volume, grid_opts=opts.GridOpts(pos_left=left, pos_right=right, pos_top=f"{layout['volume']['top']}%", height=f"{layout['volume']['height']}%"))
    if show_macd and macd_chart is not None:
        grid.add(macd_chart, grid_opts=opts.GridOpts(pos_left=left, pos_right=right, pos_top=f"{layout['macd']['top']}%", height=f"{layout['macd']['height']}%"))
    if show_rsi and rsi_chart is not None:
        grid.add(rsi_chart, grid_opts=opts.GridOpts(pos_left=left, pos_right=right, pos_top=f"{layout['rsi']['top']}%", height=f"{layout['rsi']['height']}%"))
    if show_kdj and kdj_chart is not None:
        grid.add(kdj_chart, grid_opts=opts.GridOpts(pos_left=left, pos_right=right, pos_top=f"{layout['kdj']['top']}%", height=f"{layout['kdj']['height']}%"))

    payload = []
    for idx, row in df.reset_index(drop=True).iterrows():
        prev_close = float(df["close"].iloc[idx - 1]) if idx > 0 else float(row["close"])
        close_value = float(row["close"])
        diff = close_value - prev_close
        pct = (diff / prev_close * 100) if prev_close else 0.0
        rsi_val = float(row.get("RSI", 0.0))
        payload.append(
            {
                "date": row["date"].strftime("%Y-%m-%d"),
                "open": float(row["open"]),
                "high": float(row["high"]),
                "low": float(row["low"]),
                "close": close_value,
                "diff": diff,
                "pct": pct,
                "ma5": float(row.get("MA5", 0.0)),
                "ma20": float(ma20.iloc[idx]),
                "bollup": float(boll_upper.iloc[idx]),
                "bollmid": float(boll_mid.iloc[idx]),
                "bolllow": float(boll_lower.iloc[idx]),
                "volume": float(vol_wan[idx]),
                "amount": float((row.get("amount", 0.0) or 0.0) / 100000000.0),
                "turnover": float(row.get("turnover", 0.0) or 0.0),
                "dif": float(row.get("DIF", 0.0)),
                "dea": float(row.get("DEA", 0.0)),
                "hist": float(row.get("MACD_HIST", 0.0)),
                "rsi": rsi_val,
                "rsiStatus": "Overbought" if rsi_val >= 70 else ("Oversold" if rsi_val <= 30 else "Neutral"),
                "k": float(row.get("K", 0.0)),
                "d": float(row.get("D", 0.0)),
                "j": float(row.get("J", 0.0)),
            }
        )
    update_script = f"""
    (function(){{
      window.__linkedVolUpFlags = {json.dumps(up_flags, ensure_ascii=False)};
      const payload = {json.dumps(payload, ensure_ascii=False)};
      const chartDom = document.getElementById('{grid.chart_id}');
      const chartInst = echarts.getInstanceByDom(chartDom);
      if (!chartInst || chartDom.__linkedUpdateBound) return;
      chartDom.__linkedUpdateBound = true;
      const setText = (id,val) => {{
        const el = window.parent.document.getElementById(id) || document.getElementById(id);
        if (el) el.textContent = val;
      }};
      const setColor = (id,color) => {{
        const el = window.parent.document.getElementById(id) || document.getElementById(id);
        if (el) el.style.color = color;
      }};
      const f2 = (v)=>Number(v||0).toFixed(2);
      const f3 = (v)=>Number(v||0).toFixed(3);
      const update = (idx) => {{
        const it = payload[idx];
        if (!it) return;
        setText('{quote_dom_prefix}-date', it.date);
        setText('{quote_dom_prefix}-open', f2(it.open));
        setText('{quote_dom_prefix}-high', f2(it.high));
        setText('{quote_dom_prefix}-low', f2(it.low));
        setText('{quote_dom_prefix}-close', f2(it.close));
        setText('{quote_dom_prefix}-diff', f2(it.diff));
        setText('{quote_dom_prefix}-pct', f2(it.pct)+'%');
        setText('{quote_dom_prefix}-ma5', f2(it.ma5));
        setText('{quote_dom_prefix}-ma20', f2(it.ma20));
        setText('{quote_dom_prefix}-bollup', f2(it.bollup));
        setText('{quote_dom_prefix}-bollmid', f2(it.bollmid));
        setText('{quote_dom_prefix}-bolllow', f2(it.bolllow));
        setText('volpanel-volume', f2(it.volume)+' (10k)');
        setText('volpanel-amount', f2(it.amount));
        setText('volpanel-turnover', f2(it.turnover)+'%');
        setText('macdpanel-dif', f3(it.dif));
        setText('macdpanel-dea', f3(it.dea));
        setText('macdpanel-hist', f3(it.hist));
        setText('rsipanel-value', f2(it.rsi));
        setText('rsipanel-status', it.rsiStatus);
        setText('kdjpanel-k', f2(it.k));
        setText('kdjpanel-d', f2(it.d));
        setText('kdjpanel-j', f2(it.j));

        const ref = it.close - it.diff;
        const colorByRef = (v) => Number(v) >= Number(ref) ? '#d62828' : '#0a8f39';
        setColor('{quote_dom_prefix}-date', '#111111');
        setColor('{quote_dom_prefix}-open', colorByRef(it.open));
        setColor('{quote_dom_prefix}-high', colorByRef(it.high));
        setColor('{quote_dom_prefix}-low', colorByRef(it.low));
        setColor('{quote_dom_prefix}-close', colorByRef(it.close));
        const dc = it.diff >= 0 ? '#d62828' : '#0a8f39';
        setColor('{quote_dom_prefix}-diff', dc);
        setColor('{quote_dom_prefix}-pct', dc);
      }};
      update(payload.length - 1);
      chartInst.on('updateAxisPointer', function(e){{
        const info = e.axesInfo && e.axesInfo[0];
        if (!info) return;
        update(info.value);
      }});
    }})();
    """
    grid.add_js_funcs(update_script)
    grid.add_js_funcs(
        f"""
        (function(){{
          const chartDom = document.getElementById('{grid.chart_id}');
          const chartInst = echarts.getInstanceByDom(chartDom);
          if (!chartInst || chartDom.__legendDefaultSet) return;
          chartDom.__legendDefaultSet = true;
          chartInst.dispatchAction({{type:'legendUnSelect', name:'BOLL_MID'}});
          chartInst.dispatchAction({{type:'legendUnSelect', name:'J'}});
        }})();
        """
    )
    return grid
