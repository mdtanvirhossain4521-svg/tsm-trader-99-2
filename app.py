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
      const fd = opts.body;
      const mode = (fd && fd.get && fd.get('market_mode')) || 'OTC';
      const pair = (fd && fd.get && fd.get('selected_pair')) || '';
      const tf = (fd && fd.get && fd.get('trade_time')) || '1M';
      const file = fd && fd.get && fd.get('file');
      let bull = 0, bear = 0;
      if (file && file.arrayBuffer) {{
        const bmp = await createImageBitmap(file).catch(() => null);
        if (bmp) {{
          const c = document.createElement('canvas');
          c.width = 160; c.height = 100;
          const ctx = c.getContext('2d');
          ctx.drawImage(bmp, 0, 0, 160, 100);
          const d = ctx.getImageData(0, 0, 160, 100).data;
          for (let i = 0; i < d.length; i += 4) {{
            const r = d[i], g = d[i+1], b = d[i+2];
            if (g > r + 28 && g > b + 20 && g > 80) bull++;
            else if (r > g + 28 && r > b + 20 && r > 80) bear++;
          }}
        }}
      }}
      const tot = bull + bear;
      if (tot < 20) {{
        return new Response(JSON.stringify({{ detail: 'NO TRADE — Low candle density' }}), {{ status: 400 }});
      }}
      const diff = ((bull - bear) / tot) * 100;
      const signal = diff > 8 ? 'BUY (CALL)' : diff < -8 ? 'SELL (PUT)' : 'WAIT / NO TRADE';
      const trend = diff > 8 ? 'BULLISH FLOW' : diff < -8 ? 'BEARISH FLOW' : 'MIXED / CHOP';
      const conf = diff === 0 ? 50 : Math.min(84, Math.round((56 + Math.abs(diff) * 0.6) * 10) / 10);
      return new Response(
        JSON.stringify({{ signal, confidence: conf, trend: `${{trend}} (${{pair}} • ${{mode}} • ${{tf}})` }}),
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
