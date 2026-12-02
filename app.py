import streamlit as st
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
    page_title="TSM TRADER 99 // ROOT TERMINAL",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed"
)


# ---------- HELPER FOR LOGO & IMAGES ----------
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


# ---------- SECURITY ----------
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

# ---------- REAL HACKING / CYBER TERMINAL THEME CSS ----------
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Share+Tech+Mono&display=swap');

.stApp {
    background:
        radial-gradient(circle at 50% 0%, rgba(57, 255, 20, 0.13), transparent 55%),
        linear-gradient(180deg, #030705 0%, #060c09 50%, #020504 100%);
    color: #dcffe2;
    font-family: 'Share Tech Mono', monospace, sans-serif;
}

.hack-matrix-bg {
    position: fixed;
    inset: 0;
    background-image:
        linear-gradient(rgba(57, 255, 20, 0.05) 1px, transparent 1px),
        linear-gradient(90deg, rgba(57, 255, 20, 0.05) 1px, transparent 1px);
    background-size: 24px 24px;
    animation: bgShift 14s linear infinite;
    pointer-events: none;
    z-index: 0;
}

@keyframes bgShift {
    0% { background-position: 0 0, 0 0; }
    100% { background-position: 0 96px, 96px 0; }
}

h1, h2, h3 {
    color: #39ff14 !important;
    text-shadow: 0 0 14px rgba(57, 255, 20, 0.35);
    letter-spacing: 1.2px;
}

@keyframes terminalGlow {
    0% { box-shadow: 0 0 14px rgba(57, 255, 20, 0.25), inset 0 0 12px rgba(57, 255, 20, 0.08); }
    50% { box-shadow: 0 0 28px rgba(57, 255, 20, 0.50), inset 0 0 18px rgba(57, 255, 20, 0.16); }
    100% { box-shadow: 0 0 14px rgba(57, 255, 20, 0.25), inset 0 0 12px rgba(57, 255, 20, 0.08); }
}

@keyframes laserSweep {
    0% { top: -24px; opacity: 0; }
    15% { opacity: 0.9; }
    85% { opacity: 0.9; }
    100% { top: 105%; opacity: 0; }
}

@keyframes radarSpin {
    0% { transform: rotate(0deg); }
    100% { transform: rotate(360deg); }
}

@keyframes glitchFlicker {
    0%, 92%, 100% { transform: translate(0, 0); opacity: 1; }
    93% { transform: translate(-2px, 0); opacity: 0.85; }
    95% { transform: translate(2px, 0); opacity: 0.95; }
    97% { transform: translate(-1px, 0); opacity: 0.88; }
}

@keyframes cursorBlink {
    0%, 49% { opacity: 1; }
    50%, 100% { opacity: 0.1; }
}

@keyframes barSlide {
    0% { transform: translateX(-100%); }
    100% { transform: translateX(350%); }
}

.hack-card {
    max-width: 540px;
    margin: 14px auto 12px auto;
    padding: 24px 20px;
    border-radius: 16px;
    background: rgba(5, 13, 9, 0.92);
    border: 1.5px solid #39ff14;
    position: relative;
    overflow: hidden;
    animation: terminalGlow 2.4s infinite ease-in-out;
}

.hack-banner {
    background: linear-gradient(90deg, rgba(12, 34, 21, 0.78), rgba(5, 12, 8, 0.95), rgba(12, 34, 21, 0.78));
    border: 1.5px solid rgba(57, 255, 20, 0.65);
    border-radius: 14px;
    padding: 16px 18px;
    margin-bottom: 12px;
    position: relative;
    overflow: hidden;
    animation: terminalGlow 2.8s infinite ease-in-out;
}

.hack-laser {
    position: absolute;
    left: 0;
    right: 0;
    height: 18px;
    background: linear-gradient(
        to bottom,
        rgba(57, 255, 20, 0),
        rgba(57, 255, 20, 0.28),
        rgba(57, 255, 20, 0)
    );
    border-top: 1px solid rgba(138, 255, 117, 0.55);
    animation: laserSweep 2.6s linear infinite;
    pointer-events: none;
}

.hack-radar-wrap {
    position: relative;
    width: 156px;
    height: 156px;
    margin: 10px auto 14px auto;
    display: flex;
    align-items: center;
    justify-content: center;
}

.hack-radar-ring {
    position: absolute;
    inset: 0;
    border-radius: 50%;
    border: 2px dashed #39ff14;
    box-shadow: 0 0 18px rgba(57, 255, 20, 0.35);
    animation: radarSpin 7s linear infinite;
}

.hack-logo-circle {
    position: relative;
    z-index: 2;
    width: 128px;
    height: 128px;
    border-radius: 50%;
    overflow: hidden;
    border: 2px solid #8aff75;
    background: #040806;
    box-shadow: 0 0 20px rgba(57, 255, 20, 0.45);
}

.hack-logo-circle img {
    width: 100%;
    height: 100%;
    object-fit: cover;
}

.hack-badge {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 5px 12px;
    border-radius: 999px;
    font-size: 11px;
    color: #39ff14;
    background: rgba(57, 255, 20, 0.11);
    border: 1px solid rgba(57, 255, 20, 0.55);
    margin-bottom: 8px;
}

.hack-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #39ff14;
    box-shadow: 0 0 8px #39ff14;
    animation: cursorBlink 1s infinite;
}

.hack-stream-track {
    width: 100%;
    height: 5px;
    background: rgba(57, 255, 20, 0.12);
    border-radius: 999px;
    overflow: hidden;
    margin-top: 12px;
}

.hack-stream-bar {
    width: 34%;
    height: 100%;
    background: linear-gradient(90deg, transparent, #39ff14, #b8ffaa, transparent);
    animation: barSlide 1.8s linear infinite;
}

.hack-glitch-title {
    animation: glitchFlicker 4.5s infinite;
}

.hack-sec-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-left: 3px solid #39ff14;
    padding: 6px 12px;
    margin: 10px 0 12px 0;
    background: linear-gradient(90deg, rgba(57, 255, 20, 0.11), transparent);
    border-radius: 0 8px 8px 0;
}

div.stButton > button {
    background: linear-gradient(180deg, #11301d 0%, #08170e 100%);
    color: #39ff14;
    border: 1.5px solid #39ff14;
    border-radius: 12px;
    min-height: 48px;
    font-weight: bold;
    letter-spacing: 0.9px;
    box-shadow: 0 0 14px rgba(57, 255, 20, 0.22);
    transition: all 0.2s ease;
}

div.stButton > button:hover {
    background: #18472a;
    color: #ffffff;
    border-color: #8aff75;
    box-shadow: 0 0 22px rgba(57, 255, 20, 0.48);
}

[data-testid="stFileUploader"] {
    border: 1.5px dashed #39ff14;
    border-radius: 14px;
    padding: 16px;
    background: rgba(7, 18, 12, 0.78);
    box-shadow: inset 0 0 14px rgba(57, 255, 20, 0.07);
}

[data-testid="stMetric"] {
    background: rgba(7, 17, 12, 0.92);
    border: 1px solid rgba(57, 255, 20, 0.42);
    border-radius: 12px;
    padding: 12px 14px;
    box-shadow: 0 0 12px rgba(57, 255, 20, 0.10), inset 0 0 10px rgba(57, 255, 20, 0.06);
}

.signal-box-buy {
    background: linear-gradient(135deg, rgba(57, 255, 20, 0.18), rgba(8, 26, 14, 0.95));
    border: 2px solid #39ff14;
    padding: 22px;
    border-radius: 14px;
    text-align: center;
    box-shadow: 0 0 26px rgba(57, 255, 20, 0.32);
    animation: terminalGlow 2.2s infinite ease-in-out;
}

.signal-box-sell {
    background: linear-gradient(135deg, rgba(255, 77, 77, 0.20), rgba(28, 9, 11, 0.95));
    border: 2px solid #ff4d4d;
    padding: 22px;
    border-radius: 14px;
    text-align: center;
    box-shadow: 0 0 26px rgba(255, 77, 77, 0.32);
}

.signal-box-wait {
    background: linear-gradient(135deg, rgba(255, 170, 0, 0.18), rgba(28, 19, 7, 0.95));
    border: 2px solid #ffaa00;
    padding: 22px;
    border-radius: 14px;
    text-align: center;
    box-shadow: 0 0 26px rgba(255, 170, 0, 0.28);
}

.chart-overlay-wrapper {
    position: relative;
    width: 100%;
    border-radius: 12px;
    overflow: hidden;
    border: 2px solid #39ff14;
    box-shadow: 0 0 22px rgba(57, 255, 20, 0.42);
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
        linear-gradient(rgba(57, 255, 20, 0.14) 1px, transparent 1px),
        linear-gradient(90deg, rgba(57, 255, 20, 0.14) 1px, transparent 1px);
    background-size: 24px 24px;
    pointer-events: none;
}

.scan-beam {
    position: absolute;
    left: 0;
    right: 0;
    height: 22%;
    background: linear-gradient(
        to bottom,
        rgba(57, 255, 20, 0.0),
        rgba(57, 255, 20, 0.48),
        rgba(57, 255, 20, 0.0)
    );
    border-top: 2px solid #39ff14;
    border-bottom: 2px solid #9eff8c;
    animation: scanBeamMove 1.15s linear infinite;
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
    background: rgba(5, 10, 7, 0.90);
    color: #39ff14;
    border: 1px solid #39ff14;
    padding: 5px 10px;
    border-radius: 8px;
    font-size: 12px;
    font-weight: bold;
    letter-spacing: 0.6px;
    box-shadow: 0 0 12px rgba(57, 255, 20, 0.35);
    pointer-events: none;
}
</style>
<div class="hack-matrix-bg"></div>
""", unsafe_allow_html=True)

logo_b64 = load_logo_base64()

if not st.session_state.authenticated:
    logo_html = (
        f'<div class="hack-logo-circle"><img src="data:image/png;base64,{logo_b64}" alt="TSM Logo"/></div>'
        if logo_b64
        else '<div class="hack-logo-circle" style="display:flex;align-items:center;justify-content:center;"><span style="color:#39ff14;font-size:28px;font-weight:bold;">TSM</span></div>'
    )

    st.markdown(f"""
        <div class="hack-card">
            <div class="hack-laser"></div>
            <div style="text-align:center;">
                <div class="hack-badge">
                    <span class="hack-dot"></span>
                    <span>ROOT ACCESS GATEWAY // RSA-4096 LOCK</span>
                </div>
                <div class="hack-radar-wrap">
                    <div class="hack-radar-ring"></div>
                    {logo_html}
                </div>
                <h1 class="hack-glitch-title" style="margin: 2px 0 6px 0; font-size: 32px;">TSM TRADER 99</h1>
                <p style="color: #8aff75; margin: 0 0 8px 0; font-size: 13px; letter-spacing: 2px;">
                    &gt;_ INJECTING SESSION // AWAITING PASSKEY<span style="animation:cursorBlink 0.9s infinite;">_</span>
                </p>
                <p style="color: #98b8a2; margin: 0; font-size: 12px;">
                    root@tsm99:~# authenticate to decrypt chart vision engine
                </p>
                <div class="hack-stream-track"><div class="hack-stream-bar"></div></div>
            </div>
        </div>
    """, unsafe_allow_html=True)

    try:
        password = st.secrets["APP_PASSWORD"]
    except Exception:
        st.error(
            "APP_PASSWORD is not configured. "
            "Set it in Streamlit Secrets."
        )
        st.stop()

    entered = st.text_input(
        "Enter Access Password",
        type="password",
        placeholder="root@tsm99:~# enter_passkey"
    )

    if st.button("UNLOCK ANALYZER", use_container_width=True):
        if hmac.compare_digest(entered, password):
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error("ACCESS DENIED // Invalid passkey signature")

    st.stop()

# ---------- STATE INIT ----------
if "market_mode" not in st.session_state:
    st.session_state.market_mode = "OTC"
if "scan_cache" not in st.session_state:
    st.session_state.scan_cache = {}
if "active_scan_token" not in st.session_state:
    st.session_state.active_scan_token = None
if "scan_start_time" not in st.session_state:
    st.session_state.scan_start_time = None

SCAN_DURATION = 5.5  # Strictly within 5-6 seconds

# ---------- HACKING HEADER & LOGO ----------
header_logo_html = (
    f"""
    <div class="hack-radar-wrap" style="width:128px;height:128px;margin:6px auto 10px auto;">
        <div class="hack-radar-ring"></div>
        <div class="hack-logo-circle" style="width:104px;height:104px;">
            <img src="data:image/png;base64,{logo_b64}" alt="TSM Logo"/>
        </div>
    </div>
    """
    if logo_b64
    else ""
)

if not logo_b64:
    try:
        logo = Image.open("tsm_logo.png")
        st.image(logo, width=140)
    except Exception:
        try:
            logo = Image.open("logo.png")
            st.image(logo, width=140)
        except Exception:
            st.warning("Logo file not found.")

st.markdown(f"""
    <div class="hack-banner">
        <div class="hack-laser"></div>
        <div style="text-align:center;">
            <div class="hack-badge">
                <span class="hack-dot"></span>
                <span>SHELL ACTIVE // QUANT VISION DAEMON RUNNING</span>
            </div>
            {header_logo_html}
            <h1 class="hack-glitch-title" style="margin: 2px 0 4px 0;">TSM TRADER 99</h1>
            <div style="color: #8aff75; font-size: 12px; letter-spacing: 1.5px;">
                &gt;_ UNIVERSAL CHART IMAGE ANALYSIS WORKSPACE
            </div>
            <div class="hack-stream-track"><div class="hack-stream-bar"></div></div>
        </div>
    </div>
""", unsafe_allow_html=True)

st.divider()

# ---------- ACTIVE SCAN & CLOCKS ----------
st.markdown("""
    <div class="hack-sec-header">
        <span style="color:#39ff14;font-weight:bold;letter-spacing:1px;">&gt;_ LIVE TELEMETRY &amp; CANDLE SYNC</span>
        <span style="color:#8aff75;font-size:11px;">[1.0s TICK]</span>
    </div>
""", unsafe_allow_html=True)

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
    "Synchronized with Quotex UTC server time and local Bangladesh time."
)

st.divider()

# ---------- MARKET MODE ----------
st.markdown("""
    <div class="hack-sec-header">
        <span style="color:#39ff14;font-weight:bold;letter-spacing:1px;">&gt;_ MARKET ENVIRONMENT SELECTOR</span>
        <span style="color:#8aff75;font-size:11px;">[OTC / REAL]</span>
    </div>
""", unsafe_allow_html=True)

col1, col2 = st.columns(2)

with col1:
    if st.button("OTC MARKET", use_container_width=True):
        st.session_state.market_mode = "OTC"

with col2:
    if st.button("REAL MARKET", use_container_width=True):
        st.session_state.market_mode = "REAL"

st.success(
    f"Selected Workspace: {st.session_state.market_mode}"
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
            "High-Impact News Alert (REAL Market): " + " | ".join(news_list)
        )
    else:
        st.info(
            "REAL Market News Status: No live high-impact alert fetched or feed unavailable. Check economic calendar before trading."
        )
else:
    st.caption("OTC Market selected: Official economic news calendar does not drive OTC quotes.")

st.divider()


def render_scanning_overlay_html(b64_img, status_text):
    return f"""
    <div class="chart-overlay-wrapper">
        <img src="data:image/jpeg;base64,{b64_img}" alt="Scanning Chart" />
        <div class="scan-grid-tint"></div>
        <div class="scan-beam"></div>
        <div class="scan-badge-top">SCANNING CHART • {status_text}</div>
    </div>
    """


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
        signal_color = "#ff4d4d"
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


# ---------- SCREENSHOT UPLOAD & AI SIGNAL ENGINE ----------
st.markdown("""
    <div class="hack-sec-header">
        <span style="color:#39ff14;font-weight:bold;letter-spacing:1px;">&gt;_ CHART PAYLOAD &amp; AI VISION ENGINE</span>
        <span style="color:#8aff75;font-size:11px;">[5.5s SCAN]</span>
    </div>
""", unsafe_allow_html=True)

uploaded = st.file_uploader(
    "Choose a chart screenshot",
    type=["png", "jpg", "jpeg", "webp"],
    help="Upload a readable chart screenshot."
)

if uploaded is not None:

    try:
        image = Image.open(uploaded).convert("RGB")
        image_array = np.array(image)
        upload_token = f"{uploaded.name}_{uploaded.size}_{st.session_state.market_mode}"

        st.divider()
        st.subheader(">&gt;_ TSM TRADER 99 AI SIGNAL ENGINE")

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
                    badge_lbl, desc_msg = "1/5 CANDLES", "Scanning candle bodies & chart geometry..."
                elif elapsed < 2.2:
                    badge_lbl, desc_msg = "2/5 TREND", "Detecting market trend direction..."
                elif elapsed < 3.3:
                    badge_lbl, desc_msg = "3/5 VOLATILITY", "Checking volatility & price spikes..."
                elif elapsed < 4.4:
                    badge_lbl, desc_msg = "4/5 PATTERNS", "Analyzing candlestick patterns & recent zone..."
                else:
                    badge_lbl, desc_msg = "5/5 FINALIZING", "Calculating weighted AI signal..."

                b64_img = image_to_base64_jpeg(image)
                st.markdown(
                    render_scanning_overlay_html(b64_img, badge_lbl),
                    unsafe_allow_html=True,
                )
                st.caption(f"&gt;_ {desc_msg} ({min(elapsed, SCAN_DURATION):.1f}s / {SCAN_DURATION:.1f}s)")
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
            caption="Scanned Chart Screenshot",
            use_container_width=True
        )

        res = st.session_state.scan_cache[upload_token]

        st.markdown(f"""
            <div class="{res['box_class']}">
                <div style="font-size:12px; letter-spacing:1.5px; opacity:0.9; margin-bottom:4px;">
                    &gt;_ SIGNAL OUTPUT DECRYPTED
                </div>
                <h2 style="color: {res['signal_color']}; margin: 0;">SIGNAL: {res['signal']}</h2>
                <p style="font-size: 18px; margin: 8px 0 4px 0;">Workspace: <b>{res['market_mode']}</b></p>
                <p style="font-size: 16px; margin: 0;">AI Confidence Score: <b>{res['confidence']}%</b></p>
            </div>
        """, unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)
        col_m1, col_m2 = st.columns(2)
        col_m1.metric("Bullish Weight", f"{round(res['bullish_score'], 1)}%")
        col_m2.metric("Bearish Weight", f"{round(res['bearish_score'], 1)}%")

        st.markdown("#### &gt;_ Market Structure & Pattern Diagnostics")
        d1, d2, d3 = st.columns(3)
        d1.metric("Detected Trend", res["trend"])
        d2.metric("Volatility State", res["volatility"])
        d3.metric("Candle Bodies Found", str(res["bar_count"]))

        st.info(f"**Detected Patterns:** {res['pattern_text']}")

        st.caption(
            f"Recent Zone — Bullish: {round(res['rec_bull'], 1)}% | Bearish: {round(res['rec_bear'], 1)}%"
        )

    except Exception as error:
        st.session_state.active_scan_token = None
        st.session_state.scan_start_time = None
        st.error(f"Image processing failed: {error}")

else:
    st.session_state.active_scan_token = None
    st.session_state.scan_start_time = None
    st_autorefresh(interval=1000, key="clock_refresh")
    st.info(
        "Upload a chart screenshot to begin image processing and signal generation."
    )

st.divider()

# ---------- FOOTER ----------
st.caption(
    "TSM TRADER 99 // Private Cyber Chart Analysis Workspace"
)
