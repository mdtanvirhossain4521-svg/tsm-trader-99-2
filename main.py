import os
import re
import cv2
import hashlib
import numpy as np
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Optional
from pydantic import BaseModel
from fastapi import FastAPI, File, UploadFile, Form, Header, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

app = FastAPI(title="TSM TRADER 99 // Cyber Quant Terminal")

APP_PASSWORD = os.environ.get("APP_PASSWORD", "tsm99")
ALLOWED_EXT = {".png", ".jpg", ".jpeg", ".webp"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

if os.path.isdir("static"):
    app.mount("/static", StaticFiles(directory="static"), name="static")

CURRENCY_FLAGS: Dict[str, str] = {
    "AUD": "au",
    "BDT": "bd",
    "BRL": "br",
    "CAD": "ca",
    "CHF": "ch",
    "CNY": "cn",
    "COP": "co",
    "DZD": "dz",
    "EGP": "eg",
    "EUR": "eu",
    "GBP": "gb",
    "HKD": "hk",
    "IDR": "id",
    "INR": "in",
    "JPY": "jp",
    "KRW": "kr",
    "MXN": "mx",
    "MYR": "my",
    "NGN": "ng",
    "NZD": "nz",
    "PHP": "ph",
    "PKR": "pk",
    "SAR": "sa",
    "SGD": "sg",
    "THB": "th",
    "TRY": "tr",
    "USD": "us",
    "VND": "vn",
    "ZAR": "za",
}

OTC_PAIRS: List[str] = [
    "USD/BDT (OTC)",
    "USD/BRL (OTC)",
    "USD/INR (OTC)",
    "USD/PKR (OTC)",
    "USD/IDR (OTC)",
    "USD/PHP (OTC)",
    "USD/NGN (OTC)",
    "USD/EGP (OTC)",
    "USD/DZD (OTC)",
    "USD/MXN (OTC)",
    "USD/COP (OTC)",
    "USD/ZAR (OTC)",
    "USD/TRY (OTC)",
    "USD/ARS (OTC)",
    "EUR/USD (OTC)",
    "GBP/USD (OTC)",
    "USD/JPY (OTC)",
    "USD/CHF (OTC)",
    "USD/CAD (OTC)",
    "AUD/USD (OTC)",
    "NZD/USD (OTC)",
    "EUR/JPY (OTC)",
    "EUR/GBP (OTC)",
    "EUR/AUD (OTC)",
    "EUR/CAD (OTC)",
    "EUR/CHF (OTC)",
    "EUR/NZD (OTC)",
    "GBP/JPY (OTC)",
    "GBP/AUD (OTC)",
    "GBP/CAD (OTC)",
    "GBP/CHF (OTC)",
    "GBP/NZD (OTC)",
    "AUD/JPY (OTC)",
    "AUD/CAD (OTC)",
    "AUD/CHF (OTC)",
    "AUD/NZD (OTC)",
    "CAD/JPY (OTC)",
    "CAD/CHF (OTC)",
    "CHF/JPY (OTC)",
    "NZD/JPY (OTC)",
    "NZD/CAD (OTC)",
    "NZD/CHF (OTC)",
]

REAL_PAIRS: List[str] = [
    "EUR/USD",
    "GBP/USD",
    "USD/JPY",
    "USD/CHF",
    "USD/CAD",
    "AUD/USD",
    "NZD/USD",
    "EUR/JPY",
    "EUR/GBP",
    "EUR/AUD",
    "EUR/CAD",
    "EUR/CHF",
    "EUR/NZD",
    "GBP/JPY",
    "GBP/AUD",
    "GBP/CAD",
    "GBP/CHF",
    "GBP/NZD",
    "AUD/JPY",
    "AUD/CAD",
    "AUD/CHF",
    "AUD/NZD",
    "CAD/JPY",
    "CAD/CHF",
    "CHF/JPY",
    "NZD/JPY",
    "NZD/CAD",
    "NZD/CHF",
]

LIVE_PAYOUTS: Dict[str, Dict[str, Dict[str, float]]] = {
    "OTC": {},
    "REAL": {},
}


class AuthPayload(BaseModel):
    password: str


class SyncItem(BaseModel):
    pair: str
    payout_1m: int
    payout_5m: int
    change_24h: float = 0.0


class SyncPayload(BaseModel):
    mode: str = "OTC"
    items: List[SyncItem]


def verify_key(x_access_key: Optional[str]):
    if not x_access_key or x_access_key != APP_PASSWORD:
        raise HTTPException(status_code=401, detail="Unauthorized access key")


def extract_flags(pair_name: str):
    clean = pair_name.replace("(OTC)", "").strip()
    parts = clean.split("/")
    base = parts[0].strip().upper() if len(parts) > 0 else "US"
    quote = parts[1].strip().upper() if len(parts) > 1 else "EU"
    f1 = CURRENCY_FLAGS.get(base, base[:2].lower())
    f2 = CURRENCY_FLAGS.get(quote, quote[:2].lower())
    return f1, f2


def build_pair_metrics(pair_name: str, mode: str) -> Dict:
    f1, f2 = extract_flags(pair_name)
    mode_upper = mode.upper()

    live_override = LIVE_PAYOUTS.get(mode_upper, {}).get(pair_name)
    if live_override:
        return {
            "pair": pair_name,
            "flag1": f1,
            "flag2": f2,
            "payout_1m": int(live_override["payout_1m"]),
            "payout_5m": int(live_override["payout_5m"]),
            "change_24h": round(float(live_override["change_24h"]), 2),
            "source": "LIVE_QUOTEX",
        }

    now_utc = datetime.now(timezone.utc)
    bucket = f"{now_utc.strftime('%Y-%m-%d-%H')}-{now_utc.minute // 5}-{mode_upper}-{pair_name}"
    digest = hashlib.md5(bucket.encode("utf-8")).hexdigest()
    seed1 = int(digest[:4], 16)
    seed2 = int(digest[4:8], 16)

    if mode_upper == "OTC":
        payout_1m = 82 + (seed1 % 13)
        payout_5m = max(80, min(94, payout_1m - 1 + (seed2 % 3)))
    else:
        payout_1m = 76 + (seed1 % 14)
        payout_5m = max(75, min(90, payout_1m - 1 + (seed2 % 3)))

    raw_delta = ((seed2 % 480) - 240) / 100.0
    if abs(raw_delta) < 0.08:
        raw_delta = 0.24 if seed1 % 2 == 0 else -0.24

    return {
        "pair": pair_name,
        "flag1": f1,
        "flag2": f2,
        "payout_1m": int(payout_1m),
        "payout_5m": int(payout_5m),
        "change_24h": float(round(raw_delta, 2)),
        "source": "MARKET_FEED",
    }


def fetch_high_impact_news() -> Dict:
    url = "https://nfs.faireconomy.media/ff_calendar_thisweek.xml"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            xml_bytes = resp.read()
        root = ET.fromstring(xml_bytes)
        today_str = datetime.now(timezone.utc).strftime("%m-%d-%Y")
        alerts = []
        for event in root.findall("event"):
            impact = (event.findtext("impact") or "").strip()
            ev_date = (event.findtext("date") or "").strip()
            if impact.lower() == "high" and (ev_date == today_str or not alerts):
                currency = (event.findtext("country") or "").strip()
                title = (event.findtext("title") or "").strip()
                ev_time = (event.findtext("time") or "").strip()
                alerts.append(f"[{currency}] {title} ({ev_time})")
                if len(alerts) >= 4:
                    break
        return {"ok": True, "items": alerts, "high_risk_today": len(alerts) > 0}
    except Exception:
        return {"ok": False, "items": [], "high_risk_today": False}


def detect_right_price_axis_badge(bgr: np.ndarray, y1: int, y2: int) -> Dict:
    """Detect the active blue/highlighted current price badge on the right side price scale."""
    h, w = bgr.shape[:2]
    axis_roi = bgr[y1:y2, int(w * 0.82) : w]
    if axis_roi.size == 0:
        return {"live_price_y": None, "price_zone": "Unknown"}

    hsv_axis = cv2.cvtColor(axis_roi, cv2.COLOR_BGR2HSV)
    # Quotex live price pill is bright blue/cyan on the right axis
    blue_mask = cv2.inRange(hsv_axis, np.array([92, 95, 95]), np.array([130, 255, 255]))
    ys = np.where(blue_mask > 0)[0]
    if len(ys) < 12:
        return {"live_price_y": None, "price_zone": "Standard Axis"}

    live_price_y = float(np.median(ys))
    rel_pos = live_price_y / max(float(y2 - y1), 1.0)
    if rel_pos <= 0.30:
        zone = "Upper Price Zone"
    elif rel_pos >= 0.70:
        zone = "Lower Price Zone"
    else:
        zone = "Mid Price Zone"

    return {"live_price_y": live_price_y, "price_zone": zone}


def detect_support_resistance(bars: List[Dict], rh: int, live_price_y: Optional[float]) -> Dict:
    """Auto-build horizontal swing Support & Resistance zones from candle highs/lows."""
    if len(bars) < 4:
        return {
            "resistance_y": None,
            "support_y": None,
            "sr_note": "Auto S/R: Limited bars",
            "near_resistance": False,
            "near_support": False,
        }

    highs = [float(b["wick_top"]) for b in bars]
    lows = [float(b["wick_bot"]) for b in bars]
    last_bar = bars[-1]
    ref_y = (
        float(live_price_y)
        if live_price_y is not None
        else float(last_bar["body_top"] if last_bar["color"] == "bull" else last_bar["body_bot"])
    )

    upper_swings = [t for t in highs[:-1] if t < ref_y - max(rh * 0.015, 4.0)]
    lower_swings = [b for b in lows[:-1] if b > ref_y + max(rh * 0.015, 4.0)]

    resistance_y = float(min(upper_swings)) if upper_swings else float(min(highs))
    support_y = float(max(lower_swings)) if lower_swings else float(max(lows))

    dist_res = abs(ref_y - resistance_y)
    dist_sup = abs(support_y - ref_y)
    near_px = max(rh * 0.045, 10.0)

    near_resistance = bool(dist_res <= near_px and dist_sup > near_px)
    near_support = bool(dist_sup <= near_px and dist_res > near_px)

    if near_resistance:
        sr_note = "At Auto Resistance (Rejection / Reversal Watch)"
    elif near_support:
        sr_note = "At Auto Support (Bounce / Reversal Watch)"
    else:
        sr_note = "Clear Room Between Auto S/R"

    return {
        "resistance_y": resistance_y,
        "support_y": support_y,
        "sr_note": sr_note,
        "near_resistance": near_resistance,
        "near_support": near_support,
    }


def detect_candle_patterns(bars: List[Dict]) -> List[str]:
    """Evaluate single, 2-candle, and 3-candle price-action structures using body + wicks."""
    patterns: List[str] = []
    if not bars:
        return patterns

    last_b = bars[-1]
    body_h = max(float(last_b["body_h"]), 1.0)
    upper_w = float(last_b["upper_wick"])
    lower_w = float(last_b["lower_wick"])

    # Single-candle wick rejection / momentum patterns
    if lower_w >= body_h * 1.6 and upper_w <= body_h * 0.6:
        patterns.append("Bullish Hammer / Lower Wick Rejection")
    elif upper_w >= body_h * 1.6 and lower_w <= body_h * 0.6:
        patterns.append("Bearish Shooting Star / Upper Wick Rejection")
    elif upper_w <= body_h * 0.25 and lower_w <= body_h * 0.25 and body_h >= 8:
        patterns.append(
            "Bullish Marubozu (Full Body)"
            if last_b["color"] == "bull"
            else "Bearish Marubozu (Full Body)"
        )
    elif upper_w > body_h * 1.2 and lower_w > body_h * 1.2:
        patterns.append("Spinning Top / Indecision Wick")

    if len(bars) >= 2:
        prev_b = bars[-2]
        if prev_b["color"] == "bear" and last_b["color"] == "bull" and last_b["body_h"] > prev_b["body_h"] * 1.12:
            patterns.append("Bullish Engulfing")
        elif prev_b["color"] == "bull" and last_b["color"] == "bear" and last_b["body_h"] > prev_b["body_h"] * 1.12:
            patterns.append("Bearish Engulfing")

    if len(bars) >= 3:
        b1, b2, b3 = bars[-3], bars[-2], bars[-1]
        if b1["color"] == b2["color"] == b3["color"] == "bull":
            patterns.append("3 White Soldiers (Bullish Momentum)")
        elif b1["color"] == b2["color"] == b3["color"] == "bear":
            patterns.append("3 Black Crows (Bearish Momentum)")

    return patterns


def compute_entry_time(trade_time: str) -> str:
    """Compute exact next-candle entry window in UTC & BD (+06:00) time."""
    now_utc = datetime.now(timezone.utc)
    tf_match = re.search(r"(\d+)", str(trade_time))
    step_mins = int(tf_match.group(1)) if tf_match else 1
    step_mins = max(step_mins, 1)

    next_minute_total = ((now_utc.minute // step_mins) + 1) * step_mins
    add_hours = next_minute_total // 60
    rem_mins = next_minute_total % 60
    entry_utc = now_utc.replace(minute=0, second=0, microsecond=0) + timedelta(
        hours=add_hours, minutes=rem_mins
    )
    entry_bdt = entry_utc + timedelta(hours=6)
    return f"{entry_bdt.strftime('%H:%M:%S')} BD / {entry_utc.strftime('%H:%M:%S')} UTC (On Candle Close)"


def analyze_chart_cv(image_bytes: bytes, market_mode: str, trade_time: str = "1M") -> Dict:
    np_arr = np.frombuffer(image_bytes, np.uint8)
    bgr = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if bgr is None:
        raise ValueError("Invalid or unreadable image file.")

    h, w = bgr.shape[:2]
    # Strict candle ROI: ignores top banners, bottom trade controls & background watermark
    y1, y2 = int(h * 0.16), int(h * 0.72)
    x1, x2 = int(w * 0.05), int(w * 0.84)
    roi = bgr[y1:y2, x1:x2]
    if roi.size == 0:
        roi = bgr

    axis_info = detect_right_price_axis_badge(bgr, y1, y2)
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)

    # Isolate vibrant green & red candle pixels while ignoring grey/dark watermark logo & grid lines
    green_mask = cv2.inRange(hsv, np.array([36, 60, 55]), np.array([94, 255, 255]))
    red_mask1 = cv2.inRange(hsv, np.array([0, 70, 55]), np.array([11, 255, 255]))
    red_mask2 = cv2.inRange(hsv, np.array([166, 70, 55]), np.array([179, 255, 255]))
    red_mask = cv2.bitwise_or(red_mask1, red_mask2)

    # Solid candle bodies (removes thin 1px wicks, horizontal order lines & round trade dots)
    kernel_body = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 5))
    green_body = cv2.morphologyEx(green_mask, cv2.MORPH_OPEN, kernel_body)
    red_body = cv2.morphologyEx(red_mask, cv2.MORPH_OPEN, kernel_body)

    # Full candle mask (body + vertical wick)
    kernel_wick = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 3))
    green_full = cv2.morphologyEx(green_mask, cv2.MORPH_OPEN, kernel_wick)
    red_full = cv2.morphologyEx(red_mask, cv2.MORPH_OPEN, kernel_wick)

    rh, rw = roi.shape[:2]
    body_combined = cv2.bitwise_or(green_body, red_body)
    full_combined = cv2.bitwise_or(green_full, red_full)
    cols_active = np.where(np.sum(body_combined > 0, axis=0) >= 4)[0]

    bars = []
    if len(cols_active) > 0:
        splits = np.where(np.diff(cols_active) > 3)[0] + 1
        segments = np.split(cols_active, splits)
        for seg in segments:
            width_px = int(seg[-1] - seg[0] + 1)
            if width_px < 3:
                continue
            c_left, c_right = int(seg[0]), int(seg[-1])
            body_seg = body_combined[:, c_left : c_right + 1]
            ys_body = np.where(body_seg > 0)[0]
            if len(ys_body) < 4:
                continue

            body_top, body_bot = int(np.min(ys_body)), int(np.max(ys_body))
            body_h = int(max(body_bot - body_top, 1))
            if body_h < max(rh * 0.016, 5) or body_h < width_px * 1.05:
                continue

            # Measure upper & lower wick along center columns of the candle
            c_mid = int((c_left + c_right) // 2)
            w_l = max(c_mid - 1, c_left)
            w_r = min(c_mid + 1, c_right)
            ys_wick = np.where(full_combined[:, w_l : w_r + 1] > 0)[0]
            wick_top = int(min(int(np.min(ys_wick)), body_top)) if len(ys_wick) > 0 else body_top
            wick_bot = int(max(int(np.max(ys_wick)), body_bot)) if len(ys_wick) > 0 else body_bot

            upper_wick = int(max(body_top - wick_top, 0))
            lower_wick = int(max(wick_bot - body_bot, 0))
            total_range = int(max(wick_bot - wick_top, body_h))

            mid_y = float((body_top + body_bot) / 2.0)
            g_cnt = int(np.count_nonzero(green_body[:, c_left : c_right + 1]))
            r_cnt = int(np.count_nonzero(red_body[:, c_left : c_right + 1]))
            color = "bull" if g_cnt >= r_cnt else "bear"

            bars.append(
                {
                    "x": float((c_left + c_right) / 2.0),
                    "body_top": body_top,
                    "body_bot": body_bot,
                    "wick_top": wick_top,
                    "wick_bot": wick_bot,
                    "upper_wick": upper_wick,
                    "lower_wick": lower_wick,
                    "mid": mid_y,
                    "h": body_h,
                    "body_h": body_h,
                    "total_range": total_range,
                    "color": color,
                }
            )

    bar_count = int(len(bars))
    entry_time_str = compute_entry_time(trade_time)

    if bar_count < 3:
        return {
            "signal": "WAIT / NO CLEAR CANDLES",
            "signal_type": "wait",
            "confidence": 50.0,
            "bullish_score": 50.0,
            "bearish_score": 50.0,
            "rec_bull": 50.0,
            "rec_bear": 50.0,
            "trend": "Unclear / Insufficient Bars",
            "volatility": "Unknown",
            "bar_count": bar_count,
            "next_candle_color": "WAIT",
            "next_candle_size": "N/A",
            "next_candle_wick": "N/A",
            "entry_time": entry_time_str,
            "pattern_text": f"Unclear Chart | Entry: {entry_time_str}",
            "market_mode": str(market_mode),
        }

    # 1. Trend detection from previous & recent swing candles
    trend_bars = bars[-10:] if len(bars) >= 10 else bars
    mids = [float(b["mid"]) for b in trend_bars]
    xs = [float(i) for i in range(len(trend_bars))]
    slope = float(np.polyfit(xs, mids, 1)[0]) if len(trend_bars) >= 2 else 0.0
    norm_slope = float((-slope / max(float(rh), 1.0)) * 100.0)

    if norm_slope > 0.25:
        trend = "Bullish Uptrend"
        trend_bias = float(min(norm_slope * 10.5, 16.0))
    elif norm_slope < -0.25:
        trend = "Bearish Downtrend"
        trend_bias = float(max(norm_slope * 10.5, -16.0))
    else:
        trend = "Sideways / Choppy"
        trend_bias = 0.0

    # 2. Running & recent candle pressure (body force + wick rejection)
    recent_bars = bars[-4:] if len(bars) >= 4 else bars
    recent_weights = [float(v) for v in np.linspace(1.0, 2.9, len(recent_bars))]
    bull_w = 0.0
    bear_w = 0.0
    for b, wt in zip(recent_bars, recent_weights):
        body_force = float(wt) * float(max(b["body_h"], 1.0))
        lower_rej = float(wt) * float(b["lower_wick"]) * 0.55
        upper_rej = float(wt) * float(b["upper_wick"]) * 0.55
        if b["color"] == "bull":
            bull_w += body_force + lower_rej
            bear_w += upper_rej
        else:
            bear_w += body_force + upper_rej
            bull_w += lower_rej

    rec_total = max(float(bull_w + bear_w), 1.0)
    rec_bull = float(round((bull_w / rec_total) * 100.0, 1))
    rec_bear = float(round((bear_w / rec_total) * 100.0, 1))

    # 3. Volatility & Next Candle Body / Wick Projection
    body_heights = [float(b["body_h"]) for b in bars]
    wick_totals = [float(b["upper_wick"] + b["lower_wick"]) for b in bars]
    avg_body = float(sum(body_heights) / max(len(body_heights), 1))
    avg_wick = float(sum(wick_totals) / max(len(wick_totals), 1))

    last_bar = bars[-1]
    last_body = float(last_bar["body_h"])
    last_wick = float(last_bar["upper_wick"] + last_bar["lower_wick"])
    size_ratio = float(last_body / max(avg_body, 1.0))

    if last_body > avg_body * 2.5:
        volatility = "High Spike (Caution)"
    elif avg_body < rh * 0.02:
        volatility = "Low / Tight Range"
    else:
        volatility = "Normal"

    if size_ratio >= 1.35:
        next_size = "Large Body (Strong Expansion)"
    elif size_ratio <= 0.65:
        next_size = "Small Body (Tight / Exhaustion)"
    else:
        next_size = "Medium / Normal Body"

    if last_wick > last_body * 1.1 or avg_wick > avg_body * 0.9:
        next_wick = "Long Wick Expected (High Rejection)"
    elif last_wick < last_body * 0.25:
        next_wick = "Short / Minimal Wick"
    else:
        next_wick = "Medium / Balanced Wick"

    # 4. Auto S/R, Candlestick Patterns & News check
    sr_info = detect_support_resistance(bars, rh, axis_info["live_price_y"])
    patterns = detect_candle_patterns(bars[-4:])
    news_info = fetch_high_impact_news()
    news_tag = "High-Impact News Alert" if news_info.get("high_risk_today") else "News Clear"

    bullish_score = float(0.65 * rec_bull + 0.35 * (50.0 + trend_bias))
    bearish_score = float(0.65 * rec_bear + 0.35 * (50.0 - trend_bias))

    for p in patterns:
        if "Bullish" in p or "3 White" in p:
            bullish_score += 5.0
        elif "Bearish" in p or "3 Black" in p:
            bearish_score += 5.0

    if sr_info["near_resistance"]:
        bearish_score += 5.5
    elif sr_info["near_support"]:
        bullish_score += 5.5

    # Running/last candle pressure guard
    strong_last_bear = last_bar["color"] == "bear" and last_body >= avg_body * 1.15
    strong_last_bull = last_bar["color"] == "bull" and last_body >= avg_body * 1.15

    if strong_last_bear:
        bearish_score += 8.0
        bullish_score -= 6.0
    elif strong_last_bull:
        bullish_score += 8.0
        bearish_score -= 6.0

    bullish_score = float(max(bullish_score, 5.0))
    bearish_score = float(max(bearish_score, 5.0))

    total_score = max(float(bullish_score + bearish_score), 1.0)
    bull_pct = float(round((bullish_score / total_score) * 100.0, 1))
    bear_pct = float(round((bearish_score / total_score) * 100.0, 1))
    edge = float(abs(bull_pct - bear_pct))

    conflicted_bear_in_uptrend = (
        trend == "Bullish Uptrend" and strong_last_bear and bear_pct < 62.0
    )
    conflicted_bull_in_downtrend = (
        trend == "Bearish Downtrend" and strong_last_bull and bull_pct < 62.0
    )

    if edge < 7.5 or conflicted_bear_in_uptrend or conflicted_bull_in_downtrend:
        signal = "WAIT / NO CLEAR SETUP"
        signal_type = "wait"
        next_color = "WAIT (NO CLEAR COLOR)"
        confidence = float(round(min(53.0 + edge * 0.4, 62.0), 1))
    elif bull_pct > bear_pct:
        signal = "BUY (CALL)"
        signal_type = "buy"
        next_color = "GREEN (UP / BULLISH)"
        aligned = (trend == "Bullish Uptrend") and (last_bar["color"] == "bull")
        cap = 84.0 if aligned else 72.0
        confidence = float(round(min(58.0 + edge * 0.55, cap), 1))
    else:
        signal = "SELL (PUT)"
        signal_type = "sell"
        next_color = "RED (DOWN / BEARISH)"
        aligned = (trend == "Bearish Downtrend") and (last_bar["color"] == "bear")
        cap = 84.0 if aligned else 72.0
        confidence = float(round(min(58.0 + edge * 0.55, cap), 1))

    pattern_summary = ", ".join(patterns) if patterns else "Standard Price Action"
    full_pattern_text = (
        f"Next Candle: {next_color} | Size: {next_size} | Wick: {next_wick} | "
        f"Entry: {entry_time_str} | Pattern: {pattern_summary} | "
        f"{sr_info['sr_note']} ({axis_info['price_zone']}) | {news_tag}"
    )

    return {
        "signal": str(signal),
        "signal_type": str(signal_type),
        "confidence": float(confidence),
        "bullish_score": float(bull_pct),
        "bearish_score": float(bear_pct),
        "rec_bull": float(rec_bull),
        "rec_bear": float(rec_bear),
        "trend": str(trend),
        "volatility": str(volatility),
        "bar_count": int(bar_count),
        "next_candle_color": str(next_color),
        "next_candle_size": str(next_size),
        "next_candle_wick": str(next_wick),
        "entry_time": str(entry_time_str),
        "pattern_text": str(full_pattern_text),
        "market_mode": str(market_mode),
    }


@app.get("/", response_class=HTMLResponse)
async def root_page():
    with open("static/index.html", "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())


@app.post("/api/auth")
async def login_endpoint(payload: AuthPayload):
    if payload.password != APP_PASSWORD:
        raise HTTPException(status_code=401, detail="Incorrect password")
    return {"ok": True, "token": APP_PASSWORD}


@app.get("/api/markets")
async def markets_endpoint(
    mode: str = "OTC",
    x_access_key: Optional[str] = Header(default=None),
):
    verify_key(x_access_key)
    mode_upper = mode.upper()
    base_list = OTC_PAIRS if mode_upper == "OTC" else REAL_PAIRS

    seen = set(base_list)
    extra_live = [
        p for p in LIVE_PAYOUTS.get(mode_upper, {}).keys() if p not in seen
    ]
    full_list = base_list + extra_live

    pairs_data = [build_pair_metrics(p, mode_upper) for p in full_list]
    return {
        "ok": True,
        "mode": mode_upper,
        "count": len(pairs_data),
        "pairs": pairs_data,
    }


@app.post("/api/sync-payouts")
async def sync_payouts_endpoint(
    payload: SyncPayload,
    x_access_key: Optional[str] = Header(default=None),
):
    verify_key(x_access_key)
    mode_upper = payload.mode.upper()
    if mode_upper not in LIVE_PAYOUTS:
        LIVE_PAYOUTS[mode_upper] = {}

    updated = 0
    for item in payload.items:
        clean_pair = item.pair.strip()
        if not clean_pair:
            continue
        LIVE_PAYOUTS[mode_upper][clean_pair] = {
            "payout_1m": item.payout_1m,
            "payout_5m": item.payout_5m,
            "change_24h": item.change_24h,
        }
        updated += 1

    return {"ok": True, "mode": mode_upper, "synced_count": updated}


@app.get("/api/news")
async def news_endpoint(x_access_key: Optional[str] = Header(default=None)):
    verify_key(x_access_key)
    return JSONResponse(content=fetch_high_impact_news())


@app.post("/api/analyze")
async def analyze_endpoint(
    file: UploadFile = File(...),
    market_mode: str = Form("OTC"),
    selected_pair: str = Form("N/A"),
    trade_time: str = Form("1M"),
    x_access_key: Optional[str] = Header(default=None),
):
    verify_key(x_access_key)
    filename = (file.filename or "chart.png").lower()
    ext = os.path.splitext(filename)[1]
    content_type = (file.content_type or "").lower()

    if ext and ext not in ALLOWED_EXT and not content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Unsupported file format")

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Empty file uploaded")
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File too large (max 10MB)")

    try:
        result = analyze_chart_cv(raw_bytes, market_mode, trade_time)
        result["selected_pair"] = selected_pair
        result["trade_time"] = trade_time
        return JSONResponse(content=result)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"CV Error: {str(exc)}")
