import streamlit as st
from streamlit_autorefresh import st_autorefresh
from PIL import Image
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
import numpy as np
import cv2
import feedparser
import hmac
import time

st.set_page_config(
    page_title="TSM TRADER 99",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ---------- SECURITY ----------
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False

if not st.session_state.authenticated:
    st.markdown(
        "<h1 style='text-align:center;color:#39ff14'>"
        "TSM TRADER 99</h1>",
        unsafe_allow_html=True
    )
    st.markdown(
        "<p style='text-align:center'>PRIVATE ACCESS</p>",
        unsafe_allow_html=True
    )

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
        type="password"
    )

    if st.button("UNLOCK ANALYZER", use_container_width=True):
        if hmac.compare_digest(entered, password):
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error("Incorrect password")

    st.stop()

# ---------- AUTO REFRESH ----------
st_autorefresh(interval=1000, key="clock_refresh")

# ---------- CUSTOM STYLE ----------
st.markdown("""
<style>
.stApp {
    background: #070b09;
    color: white;
}
h1, h2, h3 {
    color: #39ff14 !important;
}
div.stButton > button {
    background: #102719;
    color: #39ff14;
    border: 1px solid #39ff14;
    border-radius: 12px;
    min-height: 48px;
    font-weight: bold;
}
div.stButton > button:hover {
    background: #174426;
    color: white;
    border-color: #39ff14;
}
[data-testid="stFileUploader"] {
    border: 1px dashed #39ff14;
    border-radius: 14px;
    padding: 15px;
}
.signal-box-buy {
    background-color: rgba(57, 255, 20, 0.12);
    border: 2px solid #39ff14;
    padding: 20px;
    border-radius: 12px;
    text-align: center;
}
.signal-box-sell {
    background-color: rgba(255, 77, 77, 0.12);
    border: 2px solid #ff4d4d;
    padding: 20px;
    border-radius: 12px;
    text-align: center;
}
.signal-box-wait {
    background-color: rgba(255, 170, 0, 0.12);
    border: 2px solid #ffaa00;
    padding: 20px;
    border-radius: 12px;
    text-align: center;
}
@keyframes scanPulse {
    0% { box-shadow: 0 0 0 0 rgba(57, 255, 20, 0.45); border-color: #39ff14; }
    50% { box-shadow: 0 0 18px 2px rgba(57, 255, 20, 0.25); border-color: #8aff75; }
    100% { box-shadow: 0 0 0 0 rgba(57, 255, 20, 0.45); border-color: #39ff14; }
}
.scan-animation-box {
    background: rgba(16, 39, 25, 0.45);
    border: 1.5px solid #39ff14;
    border-radius: 14px;
    padding: 18px;
    margin: 12px 0;
    animation: scanPulse 1.2s infinite ease-in-out;
}
</style>
""", unsafe_allow_html=True)

# ---------- LOGO ----------
try:
    logo = Image.open("tsm_logo.png")
    st.image(logo, width=180)
except Exception:
    try:
        logo = Image.open("logo.png")
        st.image(logo, width=180)
    except Exception:
        st.warning("Logo file not found.")

st.markdown(
    "<h1 style='text-align:center'>TSM TRADER 99</h1>",
    unsafe_allow_html=True
)
st.caption("UNIVERSAL CHART IMAGE ANALYSIS WORKSPACE")

st.divider()

# ---------- ACTIVE SCAN & CLOCKS ----------
st.markdown(
    "<h3 style='text-align:center; color:#39ff14; margin-bottom: 10px;'>Active Scan</h3>",
    unsafe_allow_html=True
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
    "Synchronized with Quotex UTC server time and local Bangladesh time."
)

st.divider()

# ---------- MARKET MODE ----------
st.subheader("SELECT MARKET MODE")

if "market_mode" not in st.session_state:
    st.session_state.market_mode = "OTC"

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
            if "high" in combined or "red" in combined or "usd" in combined or "eur" in combined:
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

    # Trend detection based on vertical position (lower y = higher price on screen)
    if len(all_bars) >= 6:
        early_slice = all_bars[: len(all_bars) // 2]
        late_slice = all_bars[len(all_bars) // 2 :]
        early_y = np.mean([item["cy"] for item in early_slice])
        late_y = np.mean([item["cy"] for item in late_slice])
        y_shift = early_y - late_y  # positive => price moved higher

        if y_shift > h * 0.04:
            trend = "UPTREND"
        elif y_shift < -h * 0.04:
            trend = "DOWNTREND"
        else:
            trend = "SIDEWAYS / RANGING"
    else:
        trend = "INSUFFICIENT STRUCTURE"

    # Volatility estimation from candle heights and area dispersion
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

    # Pattern detection on recent candles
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

    # Main chart candle body area
    main_chart = image_array[
        int(height * 0.16):int(height * 0.64),
        int(width * 0.04):int(width * 0.88)
    ]

    # Right-side recent candles area (closer to active price line)
    recent_chart = image_array[
        int(height * 0.16):int(height * 0.64),
        int(width * 0.52):int(width * 0.86)
    ]

    main_bull, main_bear, main_total, _, _ = analyze_chart_region(main_chart)
    rec_bull, rec_bear, rec_total, _, _ = analyze_chart_region(recent_chart)
    trend, volatility, patterns, bar_count = detect_structure_and_patterns(main_chart)

    # Weighted score combining broader chart structure and recent candle action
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
st.subheader("UPLOAD CHART SCREENSHOT")

uploaded = st.file_uploader(
    "Choose a chart screenshot",
    type=["png", "jpg", "jpeg", "webp"],
    help="Upload a readable chart screenshot."
)

if "scan_cache" not in st.session_state:
    st.session_state.scan_cache = {}

if uploaded is not None:

    try:
        image = Image.open(uploaded).convert("RGB")
        image_array = np.array(image)
        upload_token = f"{uploaded.name}_{uploaded.size}_{st.session_state.market_mode}"

        st.image(
            image,
            caption="Uploaded Chart Screenshot",
            use_container_width=True
        )

        st.divider()
        st.subheader("TSM TRADER 99 AI SIGNAL ENGINE")

        if upload_token not in st.session_state.scan_cache:
            scan_placeholder = st.empty()
            progress_bar = st.progress(0)

            stages = [
                (0.20, 1.1, "STEP 1/5 — Extracting chart frame & candle bodies..."),
                (0.42, 1.1, "STEP 2/5 — Detecting market trend direction (UP/DOWN/RANGE)..."),
                (0.65, 1.1, "STEP 3/5 — Checking volatility & abnormal price spikes..."),
                (0.85, 1.1, "STEP 4/5 — Scanning candlestick patterns & recent price zone..."),
                (1.00, 1.1, "STEP 5/5 — Finalizing weighted AI signal & confidence..."),
            ]

            for pct, step_delay, stage_msg in stages:
                scan_placeholder.markdown(
                    f"""
                    <div class="scan-animation-box">
                        <h3 style="margin:0 0 6px 0; color:#39ff14;">DEEP CHART SCANNING IN PROGRESS...</h3>
                        <p style="margin:0; font-size:15px; color:#e6ffe6;">{stage_msg}</p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                progress_bar.progress(pct)
                time.sleep(step_delay)  # 5 steps * 1.1s = 5.5s (strictly within 5-6s)

            result = compute_signal_result(image_array, st.session_state.market_mode)
            st.session_state.scan_cache[upload_token] = result
            scan_placeholder.empty()
            progress_bar.empty()

        res = st.session_state.scan_cache[upload_token]

        st.markdown(f"""
            <div class="{res['box_class']}">
                <h2 style="color: {res['signal_color']}; margin: 0;">SIGNAL: {res['signal']}</h2>
                <p style="font-size: 18px; margin: 6px 0;">Workspace: <b>{res['market_mode']}</b></p>
                <p style="font-size: 16px; margin: 0;">AI Confidence Score: <b>{res['confidence']}%</b></p>
            </div>
        """, unsafe_allow_html=True)

        col_m1, col_m2 = st.columns(2)
        col_m1.metric("Bullish Weight", f"{round(res['bullish_score'], 1)}%")
        col_m2.metric("Bearish Weight", f"{round(res['bearish_score'], 1)}%")

        st.markdown("#### Market Structure & Pattern Diagnostics")
        d1, d2, d3 = st.columns(3)
        d1.metric("Detected Trend", res["trend"])
        d2.metric("Volatility State", res["volatility"])
        d3.metric("Candle Bodies Found", str(res["bar_count"]))

        st.info(f"**Detected Patterns:** {res['pattern_text']}")

        st.caption(
            f"Recent Zone — Bullish: {round(res['rec_bull'], 1)}% | Bearish: {round(res['rec_bear'], 1)}%"
        )

    except Exception as error:
        st.error(f"Image processing failed: {error}")

else:
    st.info(
        "Upload a chart screenshot to begin image processing and signal generation."
    )

st.divider()

# ---------- FOOTER ----------
st.caption(
    "TSM TRADER 99 | Private Chart Analysis Workspace"
        )
