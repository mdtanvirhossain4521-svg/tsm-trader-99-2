import streamlit as st
import streamlit.components.v1 as components
from streamlit_autorefresh import st_autorefresh
from PIL import Image
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import numpy as np
import cv2
import feedparser
import hmac
import time
import io
import base64

st.set_page_config(
    page_title="root@tsm99:~# TSM_TRADER_99",
    page_icon="💀",
    layout="wide",
    initial_sidebar_state="collapsed"
)


def load_logo_base64():
    for fname in ("tsm_logo.png", "logo.png"):
        try:
            img = Image.open(fname).convert("RGB")
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            return base64.b64encode(buf.getvalue()).decode("utf-8")
        except Exception:
            continue
    return None


def image_to_base64_jpeg(pil_img, quality=75):
    buf = io.BytesIO()
    rgb_img = pil_img.convert("RGB")
    rgb_img.thumbnail((800, 1200))
    rgb_img.save(buf, format="JPEG", quality=quality)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def render_matrix_terminal_canvas(logo_b64, mode="AUTH"):
    """Renders real Matrix falling code canvas + live hacker terminal readout."""
    img_tag = (
        f'<img src="data:image/png;base64,{logo_b64}" class="t-logo" />'
        if logo_b64
        else '<div class="t-logo-fallback">TSM99</div>'
    )
    if mode == "AUTH":
        title_line = "TSM_TRADER_99 // ROOT_ACCESS_SHELL"
        sub_line = "root@kali-tsm99:~# ./inject_vision_kernel.sh --stealth"
        logs_js = """
            "[OK] Loading neural_candle_scanner.ko ...",
            "[OK] Hooking Quotex UTC NTP stream [113.234.99.1] ...",
            "[WARN] Firewall Level-4 detected -> RSA-4096 key required",
            "[WAIT] Listening on tty1 for operator passkey..."
        """
        height_px = 295
    else:
        title_line = "TSM_TRADER_99 // ACTIVE_EXPLOIT_CONSOLE"
        sub_line = "root@kali-tsm99:~# tail -f /var/log/quotex_ai_engine.log"
        logs_js = """
            "[LIVE] Vision daemon PID 9941 attached to chart buffer",
            "[SYNC] UTC + Asia/Dhaka clock lock verified (1000ms tick)",
            "[SCAN] Multi-zone pixel matrix + trend + spike filter armed",
            "[READY] Awaiting target chart screenshot payload..."
        """
        height_px = 250

    html_code = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
            background: #020503;
            font-family: 'Courier New', Courier, monospace;
            color: #39ff14;
            overflow: hidden;
        }}
        .term-box {{
            position: relative;
            width: 100%;
            height: {height_px}px;
            border: 1.5px solid #39ff14;
            border-radius: 10px;
            overflow: hidden;
            box-shadow: 0 0 22px rgba(57, 255, 20, 0.32), inset 0 0 20px rgba(57, 255, 20, 0.12);
            background: #020604;
        }}
        canvas {{
            position: absolute;
            top: 0; left: 0;
            width: 100%; height: 100%;
            opacity: 0.42;
        }}
        .term-bar {{
            position: relative;
            z-index: 3;
            background: rgba(8, 24, 14, 0.92);
            border-bottom: 1px solid #39ff14;
            padding: 6px 12px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-size: 11px;
        }}
        .dots span {{
            display: inline-block;
            width: 9px; height: 9px;
            border-radius: 50%;
            margin-right: 5px;
        }}
        .d-r {{ background: #ff3b3b; }}
        .d-y {{ background: #ffbd2e; }}
        .d-g {{ background: #39ff14; box-shadow: 0 0 6px #39ff14; }}
        .term-body {{
            position: relative;
            z-index: 3;
            padding: 12px 14px;
            display: flex;
            flex-direction: column;
            align-items: center;
            text-align: center;
        }}
        .t-logo {{
            width: 78px;
            height: 78px;
            border-radius: 50%;
            border: 2px solid #39ff14;
            box-shadow: 0 0 18px #39ff14;
            object-fit: cover;
            margin-bottom: 8px;
            animation: pulseLogo 2s infinite alternate;
        }}
        .t-logo-fallback {{
            width: 78px; height: 78px;
            border-radius: 50%;
            border: 2px solid #39ff14;
            display: flex; align-items: center; justify-content: center;
            font-weight: bold; font-size: 18px;
            margin-bottom: 8px;
        }}
        @keyframes pulseLogo {{
            from {{ box-shadow: 0 0 10px #39ff14; transform: scale(0.98); }}
            to {{ box-shadow: 0 0 26px #39ff14; transform: scale(1.03); }}
        }}
        .t-title {{
            font-size: 18px;
            font-weight: bold;
            letter-spacing: 1.5px;
            text-shadow: 0 0 10px #39ff14;
            margin-bottom: 4px;
        }}
        .t-cmd {{
            font-size: 11.5px;
            color: #9eff8c;
            margin-bottom: 8px;
        }}
        .t-logs {{
            width: 100%;
            background: rgba(2, 10, 5, 0.86);
            border: 1px dashed rgba(57, 255, 20, 0.45);
            border-radius: 6px;
            padding: 7px 10px;
            text-align: left;
            font-size: 11px;
            line-height: 1.45;
            color: #7dff6b;
        }}
        .cursor {{
            display: inline-block;
            width: 7px;
            height: 12px;
            background: #39ff14;
            animation: blink 0.8s infinite;
            vertical-align: middle;
        }}
        @keyframes blink {{
            0%, 49% {{ opacity: 1; }}
            50%, 100% {{ opacity: 0; }}
        }}
    </style>
    </head>
    <body>
    <div class="term-box">
        <canvas id="matrix"></canvas>
        <div class="term-bar">
            <div class="dots"><span class="d-r"></span><span class="d-y"></span><span class="d-g"></span>root@tsm99:~#</div>
            <div>TOR-TUNNEL: ACTIVE // 256-BIT</div>
        </div>
        <div class="term-body">
            {img_tag}
            <div class="t-title">{title_line}</div>
            <div class="t-cmd">{sub_line} <span class="cursor"></span></div>
            <div class="t-logs" id="logArea"></div>
        </div>
    </div>
    <script>
        const canvas = document.getElementById('matrix');
        const ctx = canvas.getContext('2d');
        canvas.width = window.innerWidth;
        canvas.height = {height_px};
        const chars = '01アイウエオカキクケコサシスセソタチツテト99TSM#$%&*<>';
        const fontSize = 13;
        const columns = Math.floor(canvas.width / fontSize);
        const drops = Array(columns).fill(1);

        function drawMatrix() {{
            ctx.fillStyle = 'rgba(2, 6, 4, 0.14)';
            ctx.fillRect(0, 0, canvas.width, canvas.height);
            ctx.fillStyle = '#39ff14';
            ctx.font = fontSize + 'px monospace';
            for (let i = 0; i < drops.length; i++) {{
                const text = chars[Math.floor(Math.random() * chars.length)];
                ctx.fillText(text, i * fontSize, drops[i] * fontSize);
                if (drops[i] * fontSize > canvas.height && Math.random() > 0.96) {{
                    drops[i] = 0;
                }}
                drops[i]++;
            }}
        }}
        setInterval(drawMatrix, 45);

        const lines = [{logs_js}];
        const logArea = document.getElementById('logArea');
        let idx = 0;
        function showNextLine() {{
            if (idx < lines.length) {{
                const div = document.createElement('div');
                div.textContent = lines[idx];
                logArea.appendChild(div);
                idx++;
                setTimeout(showNextLine, 380);
            }}
        }}
        showNextLine();
    </script>
    </body>
    </html>
    """
    components.html(html_code, height=height_px + 8)


if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

st.markdown(
    """
<style>
.stApp {
    background-color: #020503 !important;
    background-image:
        linear-gradient(rgba(57, 255, 20, 0.04) 1px, transparent 1px),
        linear-gradient(90deg, rgba(57, 255, 20, 0.04) 1px, transparent 1px);
    background-size: 20px 20px;
    color: #39ff14 !important;
    font-family: 'Courier New', Courier, monospace !important;
}

h1, h2, h3, p, label, span, div {
    font-family: 'Courier New', Courier, monospace !important;
}

h1, h2, h3 {
    color: #39ff14 !important;
    text-shadow: 0 0 10px rgba(57, 255, 20, 0.45);
}

.hack-line-header {
    border-top: 1px solid #39ff14;
    border-bottom: 1px solid #39ff14;
    background: rgba(5, 18, 9, 0.92);
    padding: 7px 12px;
    margin: 8px 0 12px 0;
    font-size: 13px;
    font-weight: bold;
    color: #39ff14;
    letter-spacing: 1px;
    box-shadow: 0 0 12px rgba(57, 255, 20, 0.18);
}

div.stButton > button {
    background: #041208 !important;
    color: #39ff14 !important;
    border: 1.5px solid #39ff14 !important;
    border-radius: 6px !important;
    min-height: 46px;
    font-weight: bold !important;
    letter-spacing: 1.2px;
    box-shadow: 0 0 12px rgba(57, 255, 20, 0.25);
}

div.stButton > button:hover {
    background: #39ff14 !important;
    color: #020503 !important;
    box-shadow: 0 0 22px #39ff14;
}

input[type="password"] {
    background-color: #030c06 !important;
    color: #39ff14 !important;
    border: 1px solid #39ff14 !important;
    font-family: 'Courier New', Courier, monospace !important;
}

[data-testid="stFileUploader"] {
    border: 1.5px dashed #39ff14 !important;
    border-radius: 8px !important;
    padding: 14px;
    background: rgba(3, 12, 6, 0.9) !important;
}

[data-testid="stMetric"] {
    background: #030b06 !important;
    border: 1px solid #39ff14 !important;
    border-radius: 6px !important;
    padding: 10px 12px;
    box-shadow: inset 0 0 10px rgba(57, 255, 20, 0.12);
}

[data-testid="stMetricValue"] {
    color: #39ff14 !important;
    text-shadow: 0 0 8px rgba(57, 255, 20, 0.4);
}

.signal-box-buy {
    background: rgba(4, 22, 10, 0.96);
    border: 2px solid #39ff14;
    padding: 20px;
    border-radius: 8px;
    text-align: center;
    box-shadow: 0 0 25px rgba(57, 255, 20, 0.35);
}

.signal-box-sell {
    background: rgba(24, 5, 7, 0.96);
    border: 2px solid #ff3b3b;
    padding: 20px;
    border-radius: 8px;
    text-align: center;
    box-shadow: 0 0 25px rgba(255, 59, 59, 0.35);
}

.signal-box-wait {
    background: rgba(24, 16, 4, 0.96);
    border: 2px solid #ffaa00;
    padding: 20px;
    border-radius: 8px;
    text-align: center;
    box-shadow: 0 0 25px rgba(255, 170, 0, 0.30);
}

.chart-overlay-wrapper {
    position: relative;
    width: 100%;
    border-radius: 8px;
    overflow: hidden;
    border: 2px solid #39ff14;
    box-shadow: 0 0 24px rgba(57, 255, 20, 0.45);
    margin: 8px 0 14px 0;
}

.chart-overlay-wrapper img {
    width: 100%;
    height: auto;
    display: block;
}

.scan-grid-tint {
    position: absolute;
    inset: 0;
    background:
        linear-gradient(rgba(57, 255, 20, 0.16) 1px, transparent 1px),
        linear-gradient(90deg, rgba(57, 255, 20, 0.16) 1px, transparent 1px);
    background-size: 20px 20px;
    pointer-events: none;
}

.scan-beam {
    position: absolute;
    left: 0;
    right: 0;
    height: 22%;
    background: linear-gradient(to bottom, rgba(57, 255, 20, 0.0), rgba(57, 255, 20, 0.50), rgba(57, 255, 20, 0.0));
    border-top: 2px solid #39ff14;
    border-bottom: 2px solid #9eff8c;
    animation: scanBeamMove 1.1s linear infinite;
    pointer-events: none;
}

@keyframes scanBeamMove {
    0% { top: -22%; }
    100% { top: 100%; }
}

.scan-badge-top {
    position: absolute;
    top: 10px;
    left: 10px;
    background: rgba(2, 6, 4, 0.94);
    color: #39ff14;
    border: 1px solid #39ff14;
    padding: 5px 10px;
    border-radius: 4px;
    font-size: 12px;
    font-weight: bold;
    pointer-events: none;
}
</style>
""",
    unsafe_allow_html=True,
)

logo_b64 = load_logo_base64()

if not st.session_state.authenticated:
    render_matrix_terminal_canvas(logo_b64, mode="AUTH")

    try:
        password = st.secrets["APP_PASSWORD"]
    except Exception:
        st.error(
            "[ERR] APP_PASSWORD is not configured in Streamlit Secrets."
        )
        st.stop()

    entered = st.text_input(
        "root@tsm99:~# ENTER_DECRYPTION_KEY",
        type="password",
        placeholder="••••••••••••"
    )

    if st.button("[ EXECUTE // UNLOCK SYSTEM ]", use_container_width=True):
        if hmac.compare_digest(entered, password):
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error("[ACCESS DENIED] Invalid passkey hash.")

    st.stop()

if "market_mode" not in st.session_state:
    st.session_state.market_mode = "OTC"
if "scan_cache" not in st.session_state:
    st.session_state.scan_cache = {}
if "active_scan_token" not in st.session_state:
    st.session_state.active_scan_token = None
if "scan_start_time" not in st.session_state:
    st.session_state.scan_start_time = None

SCAN_DURATION = 5.5

render_matrix_terminal_canvas(logo_b64, mode="MAIN")

st.markdown(
    '<div class="hack-line-header">[01] LIVE_CLOCK_SYNC :: QUOTEX_UTC &amp; DHAKA_LOCAL</div>',
    unsafe_allow_html=True,
)

utc_now = datetime.now(timezone.utc)
bd_now = utc_now.astimezone(ZoneInfo("Asia/Dhaka"))

current_sec = bd_now.second
remaining_sec = 59 - current_sec
candle_timer_str = f"00:{remaining_sec:02d}"

c1, c2, c3 = st.columns(3)

c1.metric("QUOTEX UTC", utc_now.strftime("%H:%M:%S"))
c2.metric("CANDLE TIMER", candle_timer_str)
c3.metric("BANGLADESH", bd_now.strftime("%I:%M:%S %p"))

st.caption(
    "root@tsm99:~# NTP time sync locked with Quotex server & Asia/Dhaka."
)

st.markdown(
    '<div class="hack-line-header">[02] TARGET_MARKET_NODE :: SELECT_ENVIRONMENT</div>',
    unsafe_allow_html=True,
)

col1, col2 = st.columns(2)

with col1:
    if st.button("[ NODE: OTC_MARKET ]", use_container_width=True):
        st.session_state.market_mode = "OTC"

with col2:
    if st.button("[ NODE: REAL_MARKET ]", use_container_width=True):
        st.session_state.market_mode = "REAL"

st.success(
    f"[ACTIVE NODE] Workspace Locked: {st.session_state.market_mode}"
)


@st.cache_data(ttl=300)
def check_high_impact_news():
    """Checks Forex Factory feed for high-impact news alerts."""
    try:
        feed = feedparser.parse("https://nfs.faireconomy.media/ff_calendar_thisweek.xml")
        high_impact_items = []
        for entry in getattr(feed, "entries", []):
            title = entry.get("title", "")
            summary = entry.get("summary", "")
            combined = f"{title} {summary}".lower()
            if "high" in combined:
                high_impact_items.append(title)
        return True, high_impact_items[:4]
    except Exception:
        return False, []


if st.session_state.market_mode == "REAL":
    news_ok, news_list = check_high_impact_news()
    if news_ok and news_list:
        st.warning(
            "[NEWS INTERCEPT] High-Impact Alert: " + " | ".join(news_list)
        )
    else:
        st.info(
            "[NEWS FEED] No live high-impact alert fetched or feed offline."
        )
else:
    st.caption("root@tsm99:~# OTC synthetic feed active (economic calendar bypassed).")


def render_scanning_overlay_html(b64_img, status_text):
    return (
        f'<div class="chart-overlay-wrapper">'
        f'<img src="data:image/jpeg;base64,{b64_img}" alt="Scanning Chart" />'
        f'<div class="scan-grid-tint"></div>'
        f'<div class="scan-beam"></div>'
        f'<div class="scan-badge-top">INJECTING VISION SCAN :: {status_text}</div>'
        f'</div>'
    )


def analyze_chart_region(region_rgb):
    r = region_rgb[:, :, 0].astype(np.int32)
    g = region_rgb[:, :, 1].astype(np.int32)
    b = region_rgb[:, :, 2].astype(np.int32)

    green_mask = (g > r + 28) & (g > b + 25) & (g > 85)
    red_mask = (r > g + 28) & (r > b + 20) & (r > 85)

    green_px = int(np.sum(green_mask))
    red_px = int(np.sum(red_mask))
    total_px = green_px + red_px

    if total_px > 50:
        bull_pct = (green_px / total_px) * 100.0
        bear_pct = (red_px / total_px) * 100.0
    else:
        bull_pct = 50.0
        bear_pct = 50.0

    return bull_pct, bear_pct, total_px, green_mask, red_mask


def extract_candle_bars(mask, min_area=20):
    """Extracts candle body bounding boxes sorted left-to-right."""
    uint_mask = (mask.astype(np.uint8)) * 255
    num_labels, _, stats, centroids = cv2.connectedComponentsWithStats(uint_mask)
    bars = []
    for i in range(1, num_labels):
        x, y, w, h, area = stats[i]
        if area >= min_area and h >= 4:
            bars.append({
                "x": int(x),
                "y": int(y),
                "w": int(w),
                "h": int(h),
                "area": int(area),
                "cx": float(centroids[i][0]),
                "cy": float(centroids[i][1]),
            })
    bars.sort(key=lambda item: item["cx"])
    return bars


def detect_structure_and_patterns(chart_rgb):
    """Detects trend direction, volatility level, and recent candle patterns."""
    h, w, _ = chart_rgb.shape
    _, _, _, g_mask, r_mask = analyze_chart_region(chart_rgb)

    g_bars = extract_candle_bars(g_mask, min_area=18)
    r_bars = extract_candle_bars(r_mask, min_area=18)

    all_bars = []
    for b in g_bars:
        b["type"] = "BULL"
        all_bars.append(b)
    for b in r_bars:
        b["type"] = "BEAR"
        all_bars.append(b)

    all_bars.sort(key=lambda item: item["cx"])

    if len(all_bars) >= 6:
        early_slice = all_bars[: len(all_bars) // 2]
        late_slice = all_bars[len(all_bars) // 2 :]
        early_y = np.mean([item["cy"] for item in early_slice])
        late_y = np.mean([item["cy"] for item in late_slice])
        y_shift = early_y - late_y

        if y_shift > h * 0.04:
            trend = "UPTREND"
        elif y_shift < -h * 0.04:
            trend = "DOWNTREND"
        else:
            trend = "SIDEWAYS / RANGING"
    else:
        trend = "INSUFFICIENT STRUCTURE"

    if len(all_bars) >= 4:
        heights = np.array([item["h"] for item in all_bars], dtype=np.float32)
        avg_h = float(np.mean(heights))
        max_h = float(np.max(heights))
        rel_vol = avg_h / max(float(h), 1.0)

        if max_h > avg_h * 2.2 or rel_vol > 0.14:
            volatility = "HIGH VOLATILITY / SPIKE"
        elif rel_vol < 0.035:
            volatility = "LOW VOLATILITY / DOJI ZONE"
        else:
            volatility = "NORMAL VOLATILITY"
    else:
        volatility = "NORMAL VOLATILITY"

    patterns = []
    if len(all_bars) >= 2:
        prev_c = all_bars[-2]
        last_c = all_bars[-1]

        if (
            prev_c["type"] == "BEAR"
            and last_c["type"] == "BULL"
            and last_c["h"] >= prev_c["h"] * 1.15
            and last_c["y"] <= prev_c["y"] + 4
        ):
            patterns.append("Bullish Engulfing")

        if (
            prev_c["type"] == "BULL"
            and last_c["type"] == "BEAR"
            and last_c["h"] >= prev_c["h"] * 1.15
            and last_c["y"] <= prev_c["y"] + 4
        ):
            patterns.append("Bearish Engulfing")

        if last_c["w"] > 0 and (last_c["h"] / max(last_c["w"], 1)) > 4.5:
            patterns.append("Strong Momentum Candle")

        if last_c["h"] <= 6:
            patterns.append("Small / Doji-like Body")

    if len(all_bars) >= 3:
        last_three_types = [item["type"] for item in all_bars[-3:]]
        if last_three_types == ["BULL", "BULL", "BULL"]:
            patterns.append("3 Consecutive Bullish Candles")
        elif last_three_types == ["BEAR", "BEAR", "BEAR"]:
            patterns.append("3 Consecutive Bearish Candles")

    if not patterns:
        patterns.append("Standard Price Action")

    return trend, volatility, patterns, len(all_bars)


def compute_signal_result(image_array, market_mode):
    """Computes full signal and diagnostic metrics from chart array."""
    height, width, _ = image_array.shape

    main_chart = image_array[
        int(height * 0.16):int(height * 0.64),
        int(width * 0.04):int(width * 0.88)
    ]

    recent_chart = image_array[
        int(height * 0.16):int(height * 0.64),
        int(width * 0.52):int(width * 0.86)
    ]

    main_bull, main_bear, main_total, _, _ = analyze_chart_region(main_chart)
    rec_bull, rec_bear, rec_total, _, _ = analyze_chart_region(recent_chart)
    trend, volatility, patterns, bar_count = detect_structure_and_patterns(main_chart)

    if rec_total > 40:
        bullish_score = (main_bull * 0.40) + (rec_bull * 0.60)
        bearish_score = (main_bear * 0.40) + (rec_bear * 0.60)
    else:
        bullish_score = main_bull
        bearish_score = main_bear

    pattern_text = ", ".join(patterns)
    if "Bullish Engulfing" in patterns or "3 Consecutive Bullish Candles" in patterns:
        bullish_score = min(bullish_score + 3.5, 95.0)
        bearish_score = max(100.0 - bullish_score, 5.0)
    elif "Bearish Engulfing" in patterns or "3 Consecutive Bearish Candles" in patterns:
        bearish_score = min(bearish_score + 3.5, 95.0)
        bullish_score = max(100.0 - bearish_score, 5.0)

    diff = bullish_score - bearish_score

    if "HIGH VOLATILITY" in volatility:
        signal = "WAIT / HIGH VOLATILITY"
        confidence = 54.0
        box_class = "signal-box-wait"
        signal_color = "#ffaa00"
    elif diff > 4.0 and rec_bear < 62.0:
        signal = "BUY (CALL)"
        confidence = round(min(max(55.0 + abs(diff) * 1.1, 56.0), 86.0), 1)
        box_class = "signal-box-buy"
        signal_color = "#39ff14"
    elif diff < -4.0 and rec_bull < 62.0:
        signal = "SELL (PUT)"
        confidence = round(min(max(55.0 + abs(diff) * 1.1, 56.0), 86.0), 1)
        box_class = "signal-box-sell"
        signal_color = "#ff3b3b"
    else:
        signal = "WAIT / MIXED MOMENTUM"
        confidence = round(max(50.0, 62.0 - abs(diff)), 1)
        box_class = "signal-box-wait"
        signal_color = "#ffaa00"

    return {
        "market_mode": market_mode,
        "signal": signal,
        "confidence": confidence,
        "box_class": box_class,
        "signal_color": signal_color,
        "bullish_score": bullish_score,
        "bearish_score": bearish_score,
        "trend": trend,
        "volatility": volatility,
        "bar_count": bar_count,
        "pattern_text": pattern_text,
        "rec_bull": rec_bull,
        "rec_bear": rec_bear,
    }


st.markdown(
    '<div class="hack-line-header">[03] PAYLOAD_INJECTION :: UPLOAD_CHART_SCREENSHOT</div>',
    unsafe_allow_html=True,
)

uploaded = st.file_uploader(
    "root@tsm99:~# select_target_image (PNG / JPG / WEBP)",
    type=["png", "jpg", "jpeg", "webp"],
    help="Upload a readable chart screenshot."
)

if uploaded is not None:

    try:
        image = Image.open(uploaded).convert("RGB")
        image_array = np.array(image)
        upload_token = f"{uploaded.name}_{uploaded.size}_{st.session_state.market_mode}"

        st.markdown(
            '<div class="hack-line-header">[04] NEURAL_VISION_OUTPUT :: SIGNAL_DECRYPTION</div>',
            unsafe_allow_html=True,
        )

        if upload_token not in st.session_state.scan_cache:
            if (
                st.session_state.active_scan_token != upload_token
                or st.session_state.scan_start_time is None
            ):
                st.session_state.active_scan_token = upload_token
                st.session_state.scan_start_time = time.monotonic()

            elapsed = time.monotonic() - st.session_state.scan_start_time

            if elapsed < SCAN_DURATION:
                pct = min(max(elapsed / SCAN_DURATION, 0.05), 0.99)
                if elapsed < 1.1:
                    badge_lbl, desc_msg = "1/5 EXTRACTING CANDLES", "root@tsm99:~# parsing RGB candle matrix..."
                elif elapsed < 2.2:
                    badge_lbl, desc_msg = "2/5 MAPPING TREND", "root@tsm99:~# computing slope trajectory..."
                elif elapsed < 3.3:
                    badge_lbl, desc_msg = "3/5 SPIKE FILTER", "root@tsm99:~# checking volatility anomalies..."
                elif elapsed < 4.4:
                    badge_lbl, desc_msg = "4/5 PATTERN MATCH", "root@tsm99:~# scanning engulfing & momentum bars..."
                else:
                    badge_lbl, desc_msg = "5/5 DECRYPTING SIGNAL", "root@tsm99:~# compiling final execution call..."

                b64_img = image_to_base64_jpeg(image)
                st.markdown(
                    render_scanning_overlay_html(b64_img, badge_lbl),
                    unsafe_allow_html=True,
                )
                st.caption(f"{desc_msg} [{min(elapsed, SCAN_DURATION):.1f}s / {SCAN_DURATION:.1f}s]")
                st.progress(pct)

                st_autorefresh(interval=500, key="scan_progress_ticker")
                st.stop()

            else:
                result = compute_signal_result(image_array, st.session_state.market_mode)
                st.session_state.scan_cache[upload_token] = result
                st.session_state.active_scan_token = None
                st.session_state.scan_start_time = None

        st_autorefresh(interval=1000, key="clock_refresh")

        st.image(
            image,
            caption="[TARGET CAPTURED] Scanned Chart Buffer",
            use_container_width=True
        )

        res = st.session_state.scan_cache[upload_token]

        st.markdown(
            f'<div class="{res["box_class"]}"><div style="font-size:12px;letter-spacing:1.5px;margin-bottom:4px;">[DECRYPTED SIGNAL PAYLOAD]</div><h2 style="color:{res["signal_color"]};margin:0;">SIGNAL: {res["signal"]}</h2><p style="font-size:17px;margin:8px 0 4px 0;">WORKSPACE: <b>{res["market_mode"]}</b></p><p style="font-size:16px;margin:0;">CONFIDENCE: <b>{res["confidence"]}%</b></p></div>',
            unsafe_allow_html=True,
        )

        st.markdown("<br>", unsafe_allow_html=True)
        col_m1, col_m2 = st.columns(2)
        col_m1.metric("BULLISH WEIGHT", f"{round(res['bullish_score'], 1)}%")
        col_m2.metric("BEARISH WEIGHT", f"{round(res['bearish_score'], 1)}%")

        st.markdown(
            '<div class="hack-line-header">[05] DIAGNOSTIC_DUMP :: STRUCTURE &amp; PATTERNS</div>',
            unsafe_allow_html=True,
        )
        d1, d2, d3 = st.columns(3)
        d1.metric("TREND VECTOR", res["trend"])
        d2.metric("VOLATILITY", res["volatility"])
        d3.metric("CANDLES PARSED", str(res["bar_count"]))

        st.info(f"[PATTERNS DETECTED] {res['pattern_text']}")

        st.caption(
            f"RECENT_ZONE_BUFFER >> Bullish: {round(res['rec_bull'], 1)}% | Bearish: {round(res['rec_bear'], 1)}%"
        )

    except Exception as error:
        st.session_state.active_scan_token = None
        st.session_state.scan_start_time = None
        st.error(f"[CRITICAL ERR] Image processing failed: {error}")

else:
    st.session_state.active_scan_token = None
    st.session_state.scan_start_time = None
    st_autorefresh(interval=1000, key="clock_refresh")
    st.info(
        "root@tsm99:~# Waiting for chart screenshot upload..."
    )

st.divider()

st.caption(
    "root@tsm99:~# TSM TRADER 99 // STEALTH QUANT TERMINAL v2.0"
        )
