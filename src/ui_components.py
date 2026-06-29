from __future__ import annotations

import json
import html
import uuid

import streamlit.components.v1 as components


def render_chart_with_internal_bar(
    chart_html: str,
    bar_html: str,
    height_px: int,
    extra_bottom_px: int = 48,
    zoom_title: str = "",
    zoom_payload: list[dict] | None = None,
) -> None:
    total_height = height_px + extra_bottom_px
    wrapper_id = f"chart-wrap-{uuid.uuid4().hex[:8]}"
    zoom_btn_id = f"{wrapper_id}-zoom-btn"
    zoom_modal_id = f"{wrapper_id}-zoom-modal"
    zoom_panel_id = f"{wrapper_id}-zoom-panel"
    zoom_close_id = f"{wrapper_id}-zoom-close"
    zoom_chart_id = f"{wrapper_id}-zoom-chart"
    bar_id = f"{wrapper_id}-bar"
    zoom_bar_id = f"{wrapper_id}-zoom-bar"
    safe_title = html.escape(zoom_title or "Chart Zoom").replace("'", "\\'")
    payload_json = json.dumps(zoom_payload or [], ensure_ascii=False)

    components.html(
        f"""
        <div id="{wrapper_id}" style="position:relative; width:100%; height:{total_height}px; background:#ffffff; overflow:visible;">
            {chart_html}
            <div id="{bar_id}" style="
                position:absolute;
                left:112px;
                right:18px;
                top:8px;
                z-index:20;
                pointer-events:auto;
                background:rgba(248,250,252,0.72);
                color:#334155;
                border-radius:6px;
                padding:3px 10px;
                font-size:13px;
                line-height:1.62;
            ">
                {bar_html}
                <button id="{zoom_btn_id}" style="float:right;border:1px solid #cbd5e1;background:#f8fafc;color:#334155;border-radius:6px;padding:2px 8px;font-size:12px;cursor:pointer;">Zoom</button>
            </div>
        </div>
        <script>
        (function(){{
          const zoomPayload = {payload_json};
          const root = document.getElementById('{wrapper_id}');
          const btn = document.getElementById('{zoom_btn_id}');
          if (!root || !btn || btn.__zoomBound) return;
          btn.__zoomBound = true;

          const getChartInst = () => {{
            const chartDom = root.querySelector('div[_echarts_instance_]');
            if (!chartDom) return null;
            return echarts.getInstanceByDom(chartDom);
          }};

          const parentWin = window.parent || window;
          const syncEventName = 'stockviz-sync';
          const chartKey = '{wrapper_id}';
          const clampIndex = (idx, xData) => {{
            if (!xData || !xData.length) return -1;
            const n = Number(idx);
            if (Number.isNaN(n)) return -1;
            return Math.max(0, Math.min(xData.length - 1, Math.round(n)));
          }};
          const setupMainSync = () => {{
            const chartInst = getChartInst();
            if (!chartInst || root.__syncBound) return !!chartInst;
            root.__syncBound = true;
            let applying = false;

            const getXData = () => {{
              const opt = chartInst.getOption ? chartInst.getOption() : null;
              return opt && opt.xAxis && opt.xAxis[0] && opt.xAxis[0].data ? opt.xAxis[0].data : [];
            }};
            const toIndex = (rawValue, maybeDataIndex) => {{
              if (typeof maybeDataIndex === 'number') return maybeDataIndex;
              if (typeof rawValue === 'number') return rawValue;
              const xData = getXData();
              if (typeof rawValue === 'string') {{
                const i = xData.indexOf(rawValue);
                if (i >= 0) return i;
              }}
              return -1;
            }};
            const publish = (payload) => {{
              try {{
                parentWin.dispatchEvent(new CustomEvent(syncEventName, {{
                  detail: Object.assign({{ src: chartKey }}, payload)
                }}));
              }} catch (e) {{}}
            }};
            const applySyncMessage = (evt) => {{
              const detail = evt && evt.detail ? evt.detail : null;
              if (!detail || detail.src === chartKey) return;
              if (detail.type === 'zoom') {{
                applying = true;
                try {{
                  chartInst.dispatchAction({{
                    type: 'dataZoom',
                    start: detail.start,
                    end: detail.end
                  }});
                }} catch (e) {{
                  try {{
                    chartInst.setOption({{
                      dataZoom: [
                        {{ start: detail.start, end: detail.end }},
                        {{ start: detail.start, end: detail.end }}
                      ]
                    }}, false);
                  }} catch (err) {{}}
                }}
                applying = false;
              }}
              if (detail.type === 'pointer') {{
                const xData = getXData();
                const idx = clampIndex(detail.idx, xData);
                if (idx < 0) return;
                applying = true;
                try {{
                  chartInst.dispatchAction({{
                    type: 'updateAxisPointer',
                    currTrigger: 'mousemove',
                    xAxisIndex: 0,
                    value: xData[idx]
                  }});
                  chartInst.dispatchAction({{
                    type: 'showTip',
                    seriesIndex: 0,
                    dataIndex: idx
                  }});
                }} catch (e) {{}}
                applying = false;
              }}
            }};
            parentWin.addEventListener(syncEventName, applySyncMessage);

            chartInst.on('dataZoom', function() {{
              if (applying) return;
              const opt = chartInst.getOption ? chartInst.getOption() : null;
              const dz = opt && opt.dataZoom && opt.dataZoom.length ? opt.dataZoom[0] : null;
              if (!dz) return;
              const start = (typeof dz.start === 'number') ? dz.start : 0;
              const end = (typeof dz.end === 'number') ? dz.end : 100;
              publish({{ type: 'zoom', start: start, end: end }});
            }});

            const publishPointer = (idx) => {{
              if (applying) return;
              const xData = getXData();
              const safeIdx = clampIndex(idx, xData);
              if (safeIdx < 0) return;
              publish({{ type: 'pointer', idx: safeIdx }});
            }};
            chartInst.on('updateAxisPointer', function(evt) {{
              const info = evt && evt.axesInfo && evt.axesInfo[0];
              if (!info) return;
              publishPointer(toIndex(info.value, info.dataIndex));
            }});
            chartInst.on('mousemove', function(params) {{
              if (!params) return;
              publishPointer(toIndex(params.name, params.dataIndex));
            }});
            const zr = chartInst.getZr && chartInst.getZr();
            if (zr) {{
              zr.on('mousemove', function(evt) {{
                try {{
                  const point = [evt.offsetX, evt.offsetY];
                  const raw = chartInst.convertFromPixel({{ xAxisIndex: 0 }}, point);
                  if (Array.isArray(raw) && raw.length > 0) publishPointer(toIndex(raw[0], -1));
                }} catch (e) {{}}
              }});
            }}
            return true;
          }};
          if (!setupMainSync()) {{
            let syncRetry = 0;
            const syncTimer = setInterval(function() {{
              syncRetry += 1;
              if (setupMainSync() || syncRetry > 60) clearInterval(syncTimer);
            }}, 50);
          }}

          btn.onclick = function(e) {{
            e.preventDefault();
            e.stopPropagation();
            const baseInst = getChartInst();
            if (!baseInst) return;

            const parentDoc = parentWin.document;
            const echartsLib = parentWin.echarts || window.echarts;
            if (!echartsLib) return;

            const old = parentDoc.getElementById('{zoom_modal_id}');
            if (old) old.remove();

            const modal = parentDoc.createElement('div');
            modal.id = '{zoom_modal_id}';
            const srcRect = root.getBoundingClientRect();
            modal.style.cssText = 'position:fixed;inset:0;background:rgba(15,23,42,0.42);z-index:999999;';
            modal.innerHTML = `
              <div id="{zoom_panel_id}" style="position:fixed;left:${{srcRect.left}}px;top:${{srcRect.top}}px;width:${{srcRect.width}}px;height:${{srcRect.height}}px;background:#fff;border-radius:10px;box-shadow:0 12px 30px rgba(0,0,0,0.2);overflow:hidden;transition:all .24s cubic-bezier(.2,.8,.2,1);">
                <div style="height:48px;display:flex;align-items:center;justify-content:space-between;padding:0 14px;border-bottom:1px solid #e5e7eb;">
                  <div style="font-size:16px;font-weight:600;color:#0f172a;">{safe_title}</div>
                  <button id="{zoom_close_id}" style="border:none;background:transparent;font-size:24px;line-height:1;cursor:pointer;color:#475569;">×</button>
                </div>
                <div id="{zoom_bar_id}" style="height:38px;line-height:38px;padding:0 12px;background:rgba(248,250,252,.92);color:#334155;font-size:13px;border-bottom:1px solid #e5e7eb;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">Date: --</div>
                <div id="{zoom_chart_id}" style="width:100%;height:calc(100% - 82px);"></div>
              </div>
            `;
            parentDoc.body.appendChild(modal);

            const panelEl = parentDoc.getElementById('{zoom_panel_id}');
            const zoomEl = parentDoc.getElementById('{zoom_chart_id}');
            const zoomBar = parentDoc.getElementById('{zoom_bar_id}');
            const zoomInst = echartsLib.init(zoomEl);
            zoomInst.setOption(baseInst.getOption(), true);
            const srcBar = document.getElementById('{bar_id}');
            const syncBarFromSource = () => {{
              if (!zoomBar || !srcBar) return;
              const cloned = srcBar.cloneNode(true);
              const btnInClone = cloned.querySelector('#{zoom_btn_id}');
              if (btnInClone) btnInClone.remove();
              zoomBar.innerHTML = cloned.innerHTML;
            }};
            syncBarFromSource();
            requestAnimationFrame(function(){{
              if (!panelEl) return;
              panelEl.style.left = '1.5vw';
              panelEl.style.top = '4vh';
              panelEl.style.width = '97vw';
              panelEl.style.height = '90vh';
            }});
            const mapToIndex = (rawValue, maybeDataIndex) => {{
              if (typeof maybeDataIndex === 'number') return maybeDataIndex;
              if (typeof rawValue === 'number') return rawValue;
              const opt = zoomInst.getOption ? zoomInst.getOption() : null;
              const xdata = opt && opt.xAxis && opt.xAxis[0] && opt.xAxis[0].data ? opt.xAxis[0].data : [];
              if (typeof rawValue === 'string') {{
                const i = xdata.indexOf(rawValue);
                if (i >= 0) return i;
              }}
              return -1;
            }};
            const indexFromPixel = (evt) => {{
              if (!evt) return -1;
              try {{
                const point = [evt.offsetX, evt.offsetY];
                const raw = zoomInst.convertFromPixel({{ xAxisIndex: 0 }}, point);
                if (Array.isArray(raw) && raw.length > 0) return mapToIndex(raw[0], -1);
              }} catch (e) {{}}
              return -1;
            }};
            const setInZoomBar = (id, value, color) => {{
              if (!zoomBar) return;
              const el = zoomBar.querySelector('#' + id);
              if (!el) return;
              el.textContent = value;
              if (color) el.style.color = color;
            }};
            const pickSeriesValue = (evtSeriesData, seriesNames, idx, fallback = '--') => {{
              const nameList = Array.isArray(seriesNames) ? seriesNames : [seriesNames];
              if (evtSeriesData && evtSeriesData.length) {{
                const hit = evtSeriesData.find(s => nameList.includes((s.seriesName || '')));
                if (hit && hit.data !== undefined && hit.data !== null) return hit.data;
              }}
              const opt = zoomInst.getOption ? zoomInst.getOption() : null;
              const series = opt && opt.series ? opt.series : [];
              const target = series.find(s => nameList.includes((s.name || '')));
              if (!target || !target.data || idx < 0 || idx >= target.data.length) return fallback;
              return target.data[idx];
            }};
            const fmt2 = (v) => (v === '--' || v === null || v === undefined || Number.isNaN(Number(v))) ? '--' : Number(v).toFixed(2);
            const fmt3 = (v) => (v === '--' || v === null || v === undefined || Number.isNaN(Number(v))) ? '--' : Number(v).toFixed(3);
            const updateZoomBarByIndex = (idx, evtSeriesData = []) => {{
              if (!zoomBar || idx < 0) return;
              const opt = zoomInst.getOption ? zoomInst.getOption() : null;
              const xdata = opt && opt.xAxis && opt.xAxis[0] && opt.xAxis[0].data ? opt.xAxis[0].data : [];

              if (zoomBar.querySelector('#quote-date')) {{
                const kline = (evtSeriesData || []).find(s => Array.isArray(s.data) && s.data.length >= 4);
                let open = '--', close = '--', low = '--', high = '--';
                if (kline && Array.isArray(kline.data)) {{
                  open = kline.data[0]; close = kline.data[1]; low = kline.data[2]; high = kline.data[3];
                }} else {{
                  const main = opt && opt.series && opt.series[0] && opt.series[0].data ? opt.series[0].data[idx] : null;
                  if (Array.isArray(main) && main.length >= 4) {{
                    open = main[0]; close = main[1]; low = main[2]; high = main[3];
                  }}
                }}
                const prev = (opt && opt.series && opt.series[0] && opt.series[0].data && idx > 0 && Array.isArray(opt.series[0].data[idx - 1]))
                  ? Number(opt.series[0].data[idx - 1][1]) : Number(close || 0);
                const closeNum = Number(close || 0);
                const diff = closeNum - prev;
                const pct = prev ? (diff / prev * 100) : 0;
                const c = diff >= 0 ? '#d62828' : '#0a8f39';
                setInZoomBar('quote-date', xdata[idx] || '--', '#111111');
                setInZoomBar('quote-open', fmt2(open), Number(open) >= prev ? '#d62828' : '#0a8f39');
                setInZoomBar('quote-high', fmt2(high), Number(high) >= prev ? '#d62828' : '#0a8f39');
                setInZoomBar('quote-low', fmt2(low), Number(low) >= prev ? '#d62828' : '#0a8f39');
                setInZoomBar('quote-close', fmt2(close), Number(close) >= prev ? '#d62828' : '#0a8f39');
                setInZoomBar('quote-diff', fmt2(diff), c);
                setInZoomBar('quote-pct', fmt2(pct) + '%', c);
                setInZoomBar('quote-ma5', fmt2(pickSeriesValue(evtSeriesData, 'MA5', idx)));
                setInZoomBar('quote-ma20', fmt2(pickSeriesValue(evtSeriesData, 'MA20', idx)));
                setInZoomBar('quote-bollup', fmt2(pickSeriesValue(evtSeriesData, 'BOLL_UPPER', idx)));
                setInZoomBar('quote-bollmid', fmt2(pickSeriesValue(evtSeriesData, 'BOLL_MID', idx)));
                setInZoomBar('quote-bolllow', fmt2(pickSeriesValue(evtSeriesData, 'BOLL_LOWER', idx)));
              }} else if (zoomBar.querySelector('#volpanel-volume')) {{
                const p = zoomPayload[idx] || {{}};
                const vol = (p.volume !== undefined) ? p.volume : pickSeriesValue(evtSeriesData, ['Volume'], idx, '--');
                setInZoomBar('volpanel-volume', fmt2(vol) + ' (10k)');
                if (p.amount !== undefined) setInZoomBar('volpanel-amount', fmt2(p.amount));
                if (p.turnover !== undefined) setInZoomBar('volpanel-turnover', fmt2(p.turnover) + '%');
              }} else if (zoomBar.querySelector('#macdpanel-dif')) {{
                const p = zoomPayload[idx] || {{}};
                const dif = (p.dif !== undefined) ? p.dif : pickSeriesValue(evtSeriesData, ['DIF'], idx);
                const dea = (p.dea !== undefined) ? p.dea : pickSeriesValue(evtSeriesData, ['DEA'], idx);
                const hist = (p.hist !== undefined) ? p.hist : pickSeriesValue(evtSeriesData, ['MACD Hist', 'MACD_HIST'], idx);
                setInZoomBar('macdpanel-dif', fmt3(dif));
                setInZoomBar('macdpanel-dea', fmt3(dea));
                setInZoomBar('macdpanel-hist', fmt3(hist));
              }} else if (zoomBar.querySelector('#rsipanel-value')) {{
                const p = zoomPayload[idx] || {{}};
                const rsi = Number((p.rsi !== undefined) ? p.rsi : pickSeriesValue(evtSeriesData, ['RSI'], idx, 0));
                setInZoomBar('rsipanel-value', fmt2(rsi));
                setInZoomBar('rsipanel-status', rsi >= 70 ? 'Overbought' : (rsi <= 30 ? 'Oversold' : 'Neutral'));
              }} else if (zoomBar.querySelector('#kdjpanel-k')) {{
                const p = zoomPayload[idx] || {{}};
                const kVal = (p.k !== undefined) ? p.k : pickSeriesValue(evtSeriesData, ['K'], idx);
                const dVal = (p.d !== undefined) ? p.d : pickSeriesValue(evtSeriesData, ['D'], idx);
                const jVal = (p.j !== undefined) ? p.j : pickSeriesValue(evtSeriesData, ['J'], idx);
                setInZoomBar('kdjpanel-k', fmt2(kVal));
                setInZoomBar('kdjpanel-d', fmt2(dVal));
                setInZoomBar('kdjpanel-j', fmt2(jVal));
              }}
            }};
            zoomInst.on('updateAxisPointer', function(evt){{
              const info = evt && evt.axesInfo && evt.axesInfo[0];
              if (!info) return;
              const idx = mapToIndex(info.value, info.dataIndex);
              if (idx >= 0) updateZoomBarByIndex(idx, evt.seriesData || []);
            }});
            zoomInst.on('mousemove', function(params){{
              if (!params) return;
              const idx = mapToIndex(params.name, params.dataIndex);
              if (idx >= 0) updateZoomBarByIndex(idx, params.seriesData || []);
            }});
            const zr = zoomInst.getZr && zoomInst.getZr();
            if (zr) {{
              zr.on('mousemove', function(evt){{
                const idx = indexFromPixel(evt);
                if (idx >= 0) updateZoomBarByIndex(idx, []);
              }});
            }}

            const close = () => {{
              if (panelEl) {{
                panelEl.style.left = srcRect.left + 'px';
                panelEl.style.top = srcRect.top + 'px';
                panelEl.style.width = srcRect.width + 'px';
                panelEl.style.height = srcRect.height + 'px';
              }}
              window.setTimeout(function(){{
                try {{ zoomInst.dispose(); }} catch (err) {{}}
                const m = parentDoc.getElementById('{zoom_modal_id}');
                if (m) m.remove();
              }}, 180);
            }};

            const closeBtn = parentDoc.getElementById('{zoom_close_id}');
            if (closeBtn) closeBtn.addEventListener('click', close, {{ once: true }});
            modal.addEventListener('click', function(evt) {{
              if (evt.target && evt.target.id === '{zoom_modal_id}') close();
            }});
            const escHandler = function(evt) {{
              if (evt.key === 'Escape') {{
                close();
                parentDoc.removeEventListener('keydown', escHandler);
              }}
            }};
            parentDoc.addEventListener('keydown', escHandler);

            setTimeout(function() {{
              try {{ zoomInst.resize(); }} catch (err) {{}}
            }}, 320);
            if (panelEl) {{
              panelEl.addEventListener('transitionend', function(){{
                try {{ zoomInst.resize(); }} catch (err) {{}}
              }}, {{ once: true }});
            }}
          }};
        }})();
        </script>
        """,
        height=total_height,
        scrolling=False,
    )
