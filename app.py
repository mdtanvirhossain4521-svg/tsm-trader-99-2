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
]
REAL_PAIRS = [
    "EUR/USD", "GBP/USD", "USD/JPY", "AUD/USD",
    "USD/CHF", "EUR/JPY", "GBP/JPY", "NZD/USD",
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
  const LIVE_REAL_API = {json.dumps(os.getenv("LIVE_MARKET_API_URL", "").strip())};
  const OTC_SOURCE_VERIFIED = {json.dumps(os.getenv("OTC_DATA_SOURCE_READY", "true").lower() in ("1", "true", "yes"))};

  if (LOGO_URI) {{
    document.querySelectorAll('.logo-circle img').forEach(img => {{
      img.src = LOGO_URI;
      img.style.display = 'block';
    }});
  }}

  const origFetch = window.fetch.bind(window);
  window.fetch = async function(url, opts = {{}}) {{
    const u = String(url || '');
    if (u.includes('/api/auth')) {{
      let body = {{}};
      try {{ body = JSON.parse(opts.body || '{{}}'); }} catch (_) {{}}
      const ok = String(body.password || '') === APP_PW;
      return new Response(
        JSON.stringify(ok ? {{ ok: true, token: APP_PW }} : {{ ok: false, detail: 'Incorrect password' }}),
        {{ status: ok ? 200 : 401, headers: {{ 'Content-Type': 'application/json' }} }}
      );
    }}
    if (u.includes('/api/markets')) {{
      const m = u.includes('mode=REAL') ? 'REAL' : 'OTC';
      return new Response(
        JSON.stringify({{ pairs: m === 'REAL' ? REAL_PAIRS : OTC_PAIRS }}),
        {{ status: 200, headers: {{ 'Content-Type': 'application/json' }} }}
      );
    }}
    if (u.includes('/api/analyze')) {{
      const reqKey = (opts && opts.headers && (opts.headers['X-Access-Key'] || opts.headers['x-access-key'])) || '';
      if (!reqKey || String(reqKey) !== APP_PW) {{
        return new Response(JSON.stringify({{ detail: 'Unauthorized access key' }}), {{ status: 401, headers: {{ 'Content-Type': 'application/json' }} }}));
      }}
      const fd = opts.body;
      const mode = String((fd && fd.get && fd.get('market_mode')) || 'OTC').toUpperCase();
      const pair = String((fd && fd.get && fd.get('selected_pair')) || '').trim();
      const tf = String((fd && fd.get && fd.get('trade_time')) || '1M').toUpperCase();
      const file = fd && fd.get && fd.get('file');

      const validPair = mode === 'OTC'
        ? (pair.toUpperCase().includes('OTC') && OTC_PAIRS.includes(pair))
        : (!pair.toUpperCase().includes('OTC') && REAL_PAIRS.includes(pair));
      if (!validPair) {{
        return new Response(
          JSON.stringify({{ detail: `NO TRADE — Pair/Mode mismatch (${{pair || '-'}} vs ${{mode}})` }}),
          {{ status: 400, headers: {{ 'Content-Type': 'application/json' }} }}
        );
      }}

      const allowedTfs = mode === 'REAL' ? REAL_ALLOWED_TFS : OTC_ALLOWED_TFS;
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
        try {{
          const probe = await origFetch(`${{LIVE_REAL_API}}?pair=${{encodeURIComponent(pair)}}&tf=${{encodeURIComponent(tf)}}`, {{ cache: 'no-store' }});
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
        }}
      }}

      let bull = 0, bear = 0, darkPx = 0, minX = 160, maxX = 0, minY = 100, maxY = 0;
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
        for (let y = 0; y < 100; y++) {{
          for (let x = 0; x < 160; x++) {{
            const i = (y * 160 + x) * 4;
            const r = d[i], g = d[i+1], b = d[i+2];
            if (Math.max(r, g, b) < 95) darkPx++;
            if (g > r + 28 && g > b + 20 && g > 80) {{
              bull++;
              if (x < minX) minX = x; if (x > maxX) maxX = x; if (y < minY) minY = y; if (y > maxY) maxY = y;
            }} else if (r > g + 28 && r > b + 20 && r > 80) {{
              bear++;
              if (x < minX) minX = x; if (x > maxX) maxX = x; if (y < minY) minY = y; if (y > maxY) maxY = y;
            }}
          }}
        }}
      }}
      const tot = bull + bear;
      const boundsSpan = maxX > minX && maxY > minY ? (maxX - minX) * (maxY - minY) : 0;
      if (tot < 20 || darkPx < 3200 || boundsSpan < 180) {{
        return new Response(JSON.stringify({{ detail: 'NO TRADE — Low candle density or invalid chart bounds' }}), {{ status: 400, headers: {{ 'Content-Type': 'application/json' }} }}));
      }}
      const diff = ((bull - bear) / tot) * 100;
      const signal = diff > 8 ? 'BUY (CALL)' : diff < -8 ? 'SELL (PUT)' : 'WAIT / NO TRADE';
      const trend = diff > 8 ? 'BULLISH FLOW' : diff < -8 ? 'BEARISH FLOW' : 'MIXED / CHOP';
      const conf = diff === 0 ? 50 : Math.min(84, Math.round((56 + Math.abs(diff) * 0.6) * 10) / 10);
      return new Response(
        JSON.stringify({{ signal, confidence: conf, trend: `${{trend}} (${{pair}} • ${{mode}} • ${{tf}} • ${{liveSyncStatus}})` }}),
        {{ status: 200, headers: {{ 'Content-Type': 'application/json' }} }}
      );
    }}
    return origFetch(url, opts);
  }};
}})();
</script>
"""

if raw_html:
    final_html = raw_html.replace("</body>", f"{bridge_js}\n</body>")
    components.html(final_html, height=1160, scrolling=True)
else:
    st.error("static/index.html not found.")
