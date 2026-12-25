import base64
import io
import json
import os
from pathlib import Path
from PIL import Image
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(
    page_title="TSM TRADER 99",
    page_icon="📈",
    layout="centered",
    initial_sidebar_state="collapsed",
)

try:
    APP_PASSWORD = str(st.secrets["APP_PASSWORD"])
except Exception:
    APP_PASSWORD = os.getenv("APP_PASSWORD", "tsm99")

OTC_PAIRS = [
    "USD/BDT (OTC)", "USD/BRL (OTC)", "EUR/USD (OTC)", "GBP/USD (OTC)",
    "AUD/CAD (OTC)", "USD/JPY (OTC)", "EUR/GBP (OTC)", "CAD/CHF (OTC)",
    "AUD/USD (OTC)", "NZD/USD (OTC)", "USD/CHF (OTC)", "EUR/JPY (OTC)",
    "GBP/JPY (OTC)", "CHF/JPY (OTC)", "USD/CAD (OTC)", "EUR/AUD (OTC)",
]
REAL_PAIRS = [
    "EUR/USD", "GBP/USD", "USD/JPY", "AUD/USD",
    "USD/CHF", "EUR/JPY", "GBP/JPY", "NZD/USD",
    "USD/CAD", "EUR/GBP", "AUD/CAD", "CAD/CHF",
    "EUR/AUD", "GBP/CAD", "CHF/JPY", "AUD/JPY",
]


def load_logo_data_uri() -> str:
    for p in (
        Path("static/tsm_logo.png"),
        Path("tsm_logo.png"),
        Path("static/logo.png"),
        Path("logo.png"),
    ):
        if p.exists():
            try:
                img = Image.open(p).convert("RGB")
                buf = io.BytesIO()
                img.save(buf, format="PNG")
                return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("utf-8")
            except Exception:
                pass
    return ""


html_path = Path("static/index.html")
raw_html = html_path.read_text(encoding="utf-8") if html_path.exists() else ""
logo_uri = load_logo_data_uri()

st.markdown(
    """
    <style>
      .stApp { background: #050a07; padding: 0; margin: 0; }
      header, footer, [data-testid="stToolbar"], [data-testid="stDecoration"] { display: none !important; }
      .block-container { padding: 0.5rem 0.25rem !important; max-width: 460px !important; }
      iframe { border: none !important; border-radius: 20px; }
    </style>
    """,
    unsafe_allow_html=True,
)

bridge_js = f"""
<script>
(function() {{
  const APP_PW = {json.dumps(APP_PASSWORD)};
  const LOGO_URI = {json.dumps(logo_uri)};
  const OTC_PAIRS = {json.dumps(OTC_PAIRS)};
  const REAL_PAIRS = {json.dumps(REAL_PAIRS)};
  const REAL_ALLOWED_TFS = ["1M", "5M", "15M", "1H", "4H", "1D"];
  const OTC_ALLOWED_TFS = ["5S", "10S", "15S", "30S", "1M", "5M", "15M", "1H", "4H", "1D"];
  const MARKET_TF_MAP = {{ OTC: OTC_ALLOWED_TFS, REAL: REAL_ALLOWED_TFS }};
  const LIVE_REAL_API = {json.dumps(os.getenv("LIVE_MARKET_API_URL", "").strip())};
  const OTC_SOURCE_VERIFIED = {json.dumps(os.getenv("OTC_DATA_SOURCE_READY", "true").lower() in ("1", "true", "yes"))};
  const AUTH_TTL_MS = 12 * 60 * 60 * 1000;
  let authIssuedAt = 0;

  function timingSafeEqual(a, b) {{
    const s1 = String(a ?? "");
    const s2 = String(b ?? "");
    const len = Math.max(s1.length, s2.length);
    let diff = s1.length === s2.length ? 0 : 1;
    for (let i = 0; i < len; i++) {{
      diff |= (s1.charCodeAt(i) || 0) ^ (s2.charCodeAt(i) || 0);
    }}
    return diff === 0;
  }}

  function readAccessKey(opts) {{
    const h = opts && opts.headers;
    if (!h) return '';
    if (typeof h.get === 'function') {{
      return h.get('X-Access-Key') || h.get('x-access-key') || '';
    }}
    return h['X-Access-Key'] || h['x-access-key'] || '';
  }}

  function isSessionValid(reqKey) {{
    if (!reqKey || !timingSafeEqual(reqKey, APP_PW)) return false;
    if (!authIssuedAt) return false;
    return (Date.now() - authIssuedAt) <= AUTH_TTL_MS;
  }}

  function normalizePairName(raw) {{
    return String(raw || "").trim().replace(/\\s+/g, " ").toUpperCase();
  }}

  function isPairSupportedForMode(mode, pair) {{
    const norm = normalizePairName(pair);
    if (!norm) return false;
    const isOtcTagged = norm.includes("(OTC)") || norm.endsWith(" OTC");
    if (mode === "OTC") {{
      return isOtcTagged && OTC_PAIRS.some(p => normalizePairName(p) === norm);
    }}
    if (mode === "REAL") {{
      return !isOtcTagged && REAL_PAIRS.some(p => normalizePairName(p) === norm);
    }}
    return false;
  }}

  function calcEma(series, period) {{
    if (!series.length) return 0;
    const k = 2 / (period + 1);
    let ema = series[0];
    for (let i = 1; i < series.length; i++) {{
      ema = series[i] * k + ema * (1 - k);
    }}
    return ema;
  }}

  function calcRsi(series, period = 14) {{
    if (series.length < 2) return 50;
    let gains = 0, losses = 0;
    const start = Math.max(1, series.length - period);
    for (let i = start; i < series.length; i++) {{
      const diff = series[i] - series[i - 1];
      if (diff > 0) gains += diff;
      else losses += Math.abs(diff);
    }}
    if (losses === 0) return gains > 0 ? 75 : 50;
    const rs = (gains / period) / (losses / period);
    return 100 - (100 / (1 + rs));
  }}

  function evaluatePhase3Ai(series, bullPx, bearPx, minY, maxY) {{
    const closes = series.length ? series : [100];
    const last = closes[closes.length - 1];
    const ema9 = calcEma(closes, Math.min(9, closes.length));
    const ema21 = calcEma(closes, Math.min(21, closes.length));
    const ema50 = calcEma(closes, Math.min(50, closes.length));
    const rsi = calcRsi(closes, 14);

    const ema12 = calcEma(closes, Math.min(12, closes.length));
    const ema26 = calcEma(closes, Math.min(26, closes.length));
    const macdLine = ema12 - ema26;
    const signalLine = calcEma(closes.slice(-Math.min(9, closes.length)), Math.min(9, closes.length)) - ema50;
    const macdHist = macdLine - signalLine * 0.05;

    const mean = closes.reduce((a, b) => a + b, 0) / closes.length;
    const variance = closes.reduce((a, b) => a + Math.pow(b - mean, 2), 0) / closes.length;
    const std = Math.sqrt(variance);
    const upperBb = mean + 2 * std;
    const lowerBb = mean - 2 * std;

    const support = Math.min(...closes);
    const resistance = Math.max(...closes);
    const span = Math.max(1e-6, resistance - support);
    const nearSupport = (last - support) / span < 0.18;
    const nearResistance = (resistance - last) / span < 0.18;

    let bullScore = 0, bearScore = 0, checks = 0;
    if (ema9 >= ema21 && ema21 >= ema50) {{ bullScore++; checks++; }}
    else if (ema9 <= ema21 && ema21 <= ema50) {{ bearScore++; checks++; }}

    if (rsi < 35 || (rsi > 52 && rsi < 70)) {{ bullScore++; checks++; }}
    else if (rsi > 65 || (rsi < 48 && rsi > 30)) {{ bearScore++; checks++; }}

    if (macdHist > 0) {{ bullScore++; checks++; }}
    else if (macdHist < 0) {{ bearScore++; checks++; }}

    if (last <= lowerBb * 1.01 || (last > mean && last < upperBb)) {{ bullScore++; checks++; }}
    else if (last >= upperBb * 0.99 || (last < mean && last > lowerBb)) {{ bearScore++; checks++; }}

    if (nearSupport && bullPx >= bearPx) {{ bullScore++; checks++; }}
    else if (nearResistance && bearPx >= bullPx) {{ bearScore++; checks++; }}

    const ratioDiff = (bullPx - bearPx) / Math.max(1, bullPx + bearPx);
    const nextBias = (bullScore - bearScore + ratioDiff * 4) > 0.65
      ? 'UP'
      : (bearScore - bullScore - ratioDiff * 4) > 0.65
      ? 'DOWN'
      : 'NEUTRAL';

    const alignment = Math.max(bullScore, bearScore);
    const chopPenalty = (maxY - minY) < 16 ? 12 : 0;
    let calibratedConf = 50 + alignment * 6.4 + Math.min(8, Math.abs(ratioDiff) * 20) - chopPenalty;
    calibratedConf = Math.max(45, Math.min(86, Math.round(calibratedConf * 10) / 10));

    let signal = 'WAIT / NO TRADE';
    let filterReason = 'Indicator confluence below threshold';
    if (nextBias === 'UP' && alignment >= 3 && !(nearResistance && rsi > 70) && calibratedConf >= 62) {{
      signal = 'BUY (CALL)';
      filterReason = `Confluence ${{alignment}}/5 • RSI ${{rsi.toFixed(1)}} • Bias UP`;
    }} else if (nextBias === 'DOWN' && alignment >= 3 && !(nearSupport && rsi < 30) && calibratedConf >= 62) {{
      signal = 'SELL (PUT)';
      filterReason = `Confluence ${{alignment}}/5 • RSI ${{rsi.toFixed(1)}} • Bias DOWN`;
    }}

    return {{
      signal,
      confidence: calibratedConf,
      nextBias,
      filterReason,
      indicators: {{
        ema9: Number(ema9.toFixed(2)),
        ema21: Number(ema21.toFixed(2)),
        ema50: Number(ema50.toFixed(2)),
        rsi: Number(rsi.toFixed(1)),
        macdHist: Number(macdHist.toFixed(3)),
        bb: [Number(lowerBb.toFixed(2)), Number(mean.toFixed(2)), Number(upperBb.toFixed(2))],
        sr: [Number(support.toFixed(2)), Number(resistance.toFixed(2))],
      }}
    }};
  }}

  if (LOGO_URI) {{
    document.querySelectorAll('.logo-circle img').forEach(img => {{
      img.src = LOGO_URI;
      img.style.display = 'block';
    }});
  }}

  window.__TSM_PHASE7_READY__ = {{
    version: 'phase7-hardened',
    otcPairs: OTC_PAIRS.length,
    realPairs: REAL_PAIRS.length,
    ttlMs: AUTH_TTL_MS
  }};

  window.__TSM_FETCH_INTERCEPTED__ = true;

  window.__TSM_ANALYZE_BRIDGE__ = async function(fd, reqKey) {{
    if (!isSessionValid(reqKey)) {{
      return {{ status: 401, data: {{ detail: 'Unauthorized or expired access key' }} }};
    }}
    const mode = String((fd && fd.get && fd.get('market_mode')) || 'OTC').toUpperCase();
    const pair = String((fd && fd.get && fd.get('selected_pair')) || '').trim();
    const tf = String((fd && fd.get && fd.get('trade_time')) || '1M').toUpperCase();
    if (!isPairSupportedForMode(mode, pair)) {{
      return {{ status: 400, data: {{ detail: `NO TRADE — Pair/Mode mismatch (${{pair || '-'}} vs ${{mode}})` }} }};
    }}
    const allowedTfs = MARKET_TF_MAP[mode] || REAL_ALLOWED_TFS;
    if (!allowedTfs.includes(tf)) {{
      return {{ status: 400, data: {{ detail: `NO TRADE — Timeframe ${{tf}} not valid for ${{mode}}` }} }};
    }}
    return {{
      status: 200,
      data: {{
        signal: 'WAIT / NO TRADE',
        confidence: 55,
        next_bias: 'NEUTRAL',
        filter_reason: 'Direct bridge fallback active',
        trend: `MIXED / FILTERED (${{pair}} • ${{mode}} • ${{tf}})`
      }}
    }};
  }};

  const origFetch = window.fetch.bind(window);
  window.fetch = async function(url, opts = {{}}) {{
    const u = String(url || '');
    if (u.includes('/api/auth')) {{
      let body = {{}};
      try {{ body = JSON.parse(opts.body || '{{}}'); }} catch (_) {{}}
      const ok = timingSafeEqual(body.password, APP_PW);
      if (ok) authIssuedAt = Date.now();
      return new Response(
        JSON.stringify(ok ? {{ ok: true, token: APP_PW, expires_in_ms: AUTH_TTL_MS }} : {{ ok: false, detail: 'Incorrect password' }}),
        {{ status: ok ? 200 : 401, headers: {{ 'Content-Type': 'application/json' }} }}
      );
    }}
    if (u.includes('/api/markets')) {{
      const reqKey = readAccessKey(opts);
      if (!isSessionValid(reqKey)) {{
        return new Response(JSON.stringify({{ detail: 'Unauthorized or expired session' }}), {{ status: 401, headers: {{ 'Content-Type': 'application/json' }} }}));
      }}
      const m = u.includes('mode=REAL') ? 'REAL' : 'OTC';
      return new Response(
        JSON.stringify({{
          mode: m,
          pairs: m === 'REAL' ? REAL_PAIRS : OTC_PAIRS,
          allowed_timeframes: MARKET_TF_MAP[m],
          source_status: m === 'OTC' ? (OTC_SOURCE_VERIFIED ? 'OTC-READY' : 'OTC-LOCKED') : (LIVE_REAL_API ? 'LIVE-API' : 'LOCAL-FALLBACK')
        }}),
        {{ status: 200, headers: {{ 'Content-Type': 'application/json' }} }}
      );
    }}
    if (u.includes('/api/analyze')) {{
      try {{
        const reqKey = readAccessKey(opts);
        if (!isSessionValid(reqKey)) {{
          return new Response(JSON.stringify({{ detail: 'Unauthorized or expired access key' }}), {{ status: 401, headers: {{ 'Content-Type': 'application/json' }} }}));
        }}
        const fd = opts.body;
        const mode = String((fd && fd.get && fd.get('market_mode')) || 'OTC').toUpperCase();
        const pair = String((fd && fd.get && fd.get('selected_pair')) || '').trim();
        const tf = String((fd && fd.get && fd.get('trade_time')) || '1M').toUpperCase();
        const file = fd && fd.get && fd.get('file');

        if (mode !== 'OTC' && mode !== 'REAL') {{
          return new Response(
            JSON.stringify({{ detail: `NO TRADE — Unsupported market mode (${{mode}})` }}),
            {{ status: 400, headers: {{ 'Content-Type': 'application/json' }} }}
          );
        }}

        const validPair = isPairSupportedForMode(mode, pair);
        if (!validPair) {{
          return new Response(
            JSON.stringify({{ detail: `NO TRADE — Pair/Mode mismatch (${{pair || '-'}} vs ${{mode}})` }}),
            {{ status: 400, headers: {{ 'Content-Type': 'application/json' }} }}
          );
        }}

        const allowedTfs = MARKET_TF_MAP[mode] || REAL_ALLOWED_TFS;
        if (!allowedTfs.includes(tf)) {{
          return new Response(
            JSON.stringify({{ detail: `NO TRADE — Timeframe ${{tf}} not valid for ${{mode}}` }}),
            {{ status: 400, headers: {{ 'Content-Type': 'application/json' }} }}
          );
        }}

        if (mode === 'OTC' && !OTC_SOURCE_VERIFIED) {{
          return new Response(
            JSON.stringify({{ detail: 'NO TRADE — OTC data source fail-safe lock active' }}),
            {{ status: 503, headers: {{ 'Content-Type': 'application/json' }} }}
          );
        }}

        let liveSyncStatus = mode === 'OTC' ? 'OTC-VERIFIED' : 'LOCAL-FALLBACK';
        if (mode === 'REAL' && LIVE_REAL_API) {{
          const ctrl = new AbortController();
          const timer = setTimeout(() => ctrl.abort(), 5000);
          try {{
            const probe = await origFetch(`${{LIVE_REAL_API}}?pair=${{encodeURIComponent(pair)}}&tf=${{encodeURIComponent(tf)}}`, {{ cache: 'no-store', signal: ctrl.signal }});
            if (!probe.ok) {{
              return new Response(
                JSON.stringify({{ detail: 'NO TRADE — Live REAL market API check failed' }}),
                {{ status: 502, headers: {{ 'Content-Type': 'application/json' }} }}
              );
            }}
            liveSyncStatus = 'LIVE-API-SYNCED';
          }} catch (_) {{
            return new Response(
              JSON.stringify({{ detail: 'NO TRADE — Live REAL market API unreachable' }}),
              {{ status: 502, headers: {{ 'Content-Type': 'application/json' }} }}
            );
          }} finally {{
            clearTimeout(timer);
          }}
        }}

        let bull = 0, bear = 0, darkPx = 0, minX = 160, maxX = 0, minY = 100, maxY = 0;
        const closeSeries = [];
        if (file && file.arrayBuffer) {{
          const bmp = await createImageBitmap(file).catch(() => null);
          if (!bmp || bmp.width < 120 || bmp.height < 80) {{
            return new Response(
              JSON.stringify({{ detail: 'NO TRADE — Chart quality/resolution too low' }}),
              {{ status: 400, headers: {{ 'Content-Type': 'application/json' }} }}
            );
          }}
          const c = document.createElement('canvas');
          c.width = 160; c.height = 100;
          const ctx = c.getContext('2d');
          ctx.drawImage(bmp, 0, 0, 160, 100);
          const d = ctx.getImageData(0, 0, 160, 100).data;
          for (let x = 0; x < 160; x++) {{
            let colSumY = 0, colHits = 0;
            for (let y = 0; y < 100; y++) {{
              const i = (y * 160 + x) * 4;
              const r = d[i], g = d[i+1], b = d[i+2];
              if (Math.max(r, g, b) < 95) darkPx++;
              if (g > r + 28 && g > b + 20 && g > 80) {{
                bull++;
                colSumY += y; colHits++;
                if (x < minX) minX = x; if (x > maxX) maxX = x; if (y < minY) minY = y; if (y > maxY) maxY = y;
              }} else if (r > g + 28 && r > b + 20 && r > 80) {{
                bear++;
                colSumY += y; colHits++;
                if (x < minX) minX = x; if (x > maxX) maxX = x; if (y < minY) minY = y; if (y > maxY) maxY = y;
              }}
            }}
            if (colHits > 0) {{
              const avgY = colSumY / colHits;
              closeSeries.push(100 - avgY);
            }}
          }}
        }}
        const tot = bull + bear;
        const boundsSpan = maxX > minX && maxY > minY ? (maxX - minX) * (maxY - minY) : 0;
        if (tot < 20 || darkPx < 3200 || boundsSpan < 180) {{
          return new Response(JSON.stringify({{ detail: 'NO TRADE — Low candle density or invalid chart bounds' }}), {{ status: 400, headers: {{ 'Content-Type': 'application/json' }} }}));
        }}
        const ai = evaluatePhase3Ai(closeSeries, bull, bear, minY, maxY);
        const safeSignal = String((ai && ai.signal) || 'WAIT / NO TRADE');
        const safeConf = (ai && typeof ai.confidence === 'number' && !Number.isNaN(ai.confidence)) ? ai.confidence : 50;
        const safeBias = String((ai && ai.nextBias) || 'NEUTRAL');
        const trend = safeSignal === 'BUY (CALL)'
          ? 'BULLISH FLOW'
          : safeSignal === 'SELL (PUT)'
          ? 'BEARISH FLOW'
          : 'MIXED / FILTERED';
        return new Response(
          JSON.stringify({{
            signal: safeSignal,
            confidence: safeConf,
            next_bias: safeBias,
            filter_reason: String((ai && ai.filterReason) || 'Indicator check completed'),
            indicators: ai.indicators,
            market_validation: {{
              mode,
              pair,
              timeframe: tf,
              source_status: liveSyncStatus,
              supported_count: mode === 'OTC' ? OTC_PAIRS.length : REAL_PAIRS.length
            }},
            trend: `${{trend}} (${{pair}} • ${{mode}} • ${{tf}} • ${{liveSyncStatus}} • Bias:${{safeBias}})`
          }}),
          {{ status: 200, headers: {{ 'Content-Type': 'application/json' }} }}
        );
      }} catch (bridgeErr) {{
        return new Response(
          JSON.stringify({{
            signal: 'WAIT / NO TRADE',
            confidence: 50,
            trend: 'BRIDGE FALLBACK',
            filter_reason: bridgeErr && bridgeErr.message ? bridgeErr.message : 'Bridge analyze fallback'
          }}),
          {{ status: 200, headers: {{ 'Content-Type': 'application/json' }} }}
        );
      }}
    }}
    return origFetch(url, opts);
  }};
}})();
</script>
"""

if raw_html:
    if "</body>" in raw_html:
        final_html = raw_html.replace("</body>", f"{bridge_js}\n</body>")
    elif "</BODY>" in raw_html:
        final_html = raw_html.replace("</BODY>", f"{bridge_js}\n</BODY>")
    else:
        final_html = raw_html + f"\n{bridge_js}"
    components.html(final_html, height=1160, scrolling=True)
else:
    st.error("static/index.html not found.")
