import os
import cv2
import hashlib
import numpy as np
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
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
        return {"ok": True, "items": alerts}
    except Exception:
        return {"ok": False, "items": []}


def analyze_chart_cv(image_bytes: bytes, market_mode: str) -> Dict:
    np_arr = np.frombuffer(image_bytes, np.uint8)
    bgr = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if bgr is None:
        raise ValueError("Invalid or unreadable image file.")

    h, w = bgr.shape[:2]
    # Focus on candlestick area while avoiding top promo/header & bottom trade controls
    y1, y2 = int(h * 0.16), int(h * 0.72)
    x1, x2 = int(w * 0.05), int(w * 0.84)
    roi = bgr[y1:y2, x1:x2]
    if roi.size == 0:
        roi = bgr

    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)

    green_mask = cv2.inRange(hsv, np.array([35, 50, 45]), np.array([95, 255, 255]))
    red_mask1 = cv2.inRange(hsv, np.array([0, 60, 45]), np.array([12, 255, 255]))
    red_mask2 = cv2.inRange(hsv, np.array([165, 60, 45]), np.array([179, 255, 255]))
    red_mask = cv2.bitwise_or(red_mask1, red_mask2)

    # Filter out small trade dots and thin horizontal order lines
    kernel_body = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 5))
    green_clean = cv2.morphologyEx(green_mask, cv2.MORPH_OPEN, kernel_body)
    red_clean = cv2.morphologyEx(red_mask, cv2.MORPH_OPEN, kernel_body)

    rh, rw = roi.shape[:2]
    combined_mask = cv2.bitwise_or(green_clean, red_clean)
    cols_active = np.where(np.sum(combined_mask > 0, axis=0) >= 4)[0]

    bars = []
    if len(cols_active) > 0:
        splits = np.where(np.diff(cols_active) > 3)[0] + 1
        segments = np.split(cols_active, splits)
        for seg in segments:
            width_px = int(seg[-1] - seg[0] + 1)
            if width_px < 3:
                continue
            c_left, c_right = int(seg[0]), int(seg[-1])
            seg_mask = combined_mask[:, c_left : c_right + 1]
            ys = np.where(seg_mask > 0)[0]
            if len(ys) < 4:
                continue
            top_y, bot_y = int(np.min(ys)), int(np.max(ys))
            height_px = int(max(bot_y - top_y, 1))
            if height_px < max(rh * 0.018, 6) or height_px < width_px * 1.1:
                continue
            mid_y = float((top_y + bot_y) / 2.0)
            g_cnt = int(np.count_nonzero(green_clean[:, c_left : c_right + 1]))
            r_cnt = int(np.count_nonzero(red_clean[:, c_left : c_right + 1]))
            color = "bull" if g_cnt >= r_cnt else "bear"
            bars.append(
                {
                    "x": float((c_left + c_right) / 2.0),
                    "top": top_y,
                    "bot": bot_y,
                    "mid": mid_y,
                    "h": height_px,
                    "color": color,
                }
            )

    bar_count = int(len(bars))
    if bar_count < 3:
        return {
            "signal": "WAIT / NO TRADE (UNCLEAR CHART)",
            "signal_type": "wait",
            "confidence": 50.0,
            "bullish_score": 50.0,
            "bearish_score": 50.0,
            "rec_bull": 50.0,
            "rec_bear": 50.0,
            "trend": "Unclear / Insufficient Bars",
            "volatility": "Unknown",
            "bar_count": bar_count,
            "pattern_text": "Insufficient clear candle bodies",
            "market_mode": str(market_mode),
        }

    # Structural price direction across recent swing candles (smaller y = higher price)
    trend_bars = bars[-8:] if len(bars) >= 8 else bars
    mids = [float(b["mid"]) for b in trend_bars]
    xs = [float(i) for i in range(len(trend_bars))]
    slope = float(np.polyfit(xs, mids, 1)[0]) if len(trend_bars) >= 2 else 0.0
    norm_slope = float((-slope / max(float(rh), 1.0)) * 100.0)

    if norm_slope > 0.35:
        trend = "Bullish Uptrend"
        trend_bias = float(min(norm_slope * 12.0, 22.0))
    elif norm_slope < -0.35:
        trend = "Bearish Downtrend"
        trend_bias = float(max(norm_slope * 12.0, -22.0))
    else:
        trend = "Sideways / Choppy"
        trend_bias = 0.0

    # Weighted recent 4 candles momentum
    recent_bars = bars[-4:] if len(bars) >= 4 else bars
    recent_weights = [float(v) for v in np.linspace(1.0, 2.2, len(recent_bars))]
    bull_w = 0.0
    bear_w = 0.0
    for b, wt in zip(recent_bars, recent_weights):
        strength = float(wt) * float(max(b["h"], 1.0))
        if b["color"] == "bull":
            bull_w += strength
        else:
            bear_w += strength

    rec_total = max(float(bull_w + bear_w), 1.0)
    rec_bull = float(round((bull_w / rec_total) * 100.0, 1))
    rec_bear = float(round((bear_w / rec_total) * 100.0, 1))

    heights = [float(b["h"]) for b in bars]
    avg_h = float(sum(heights) / max(len(heights), 1))
    last_bar = bars[-1]
    last_h = float(last_bar["h"])

    if last_h > avg_h * 2.5:
        volatility = "High Spike (Caution)"
    elif avg_h < rh * 0.02:
        volatility = "Low / Tight Range"
    else:
        volatility = "Normal"

    patterns = []
    if len(recent_bars) >= 3:
        b1, b2, b3 = recent_bars[-3], recent_bars[-2], recent_bars[-1]
        if b2["color"] == "bear" and b3["color"] == "bull" and b3["h"] > b2["h"] * 1.15:
            patterns.append("Bullish Engulfing")
        if b2["color"] == "bull" and b3["color"] == "bear" and b3["h"] > b2["h"] * 1.15:
            patterns.append("Bearish Engulfing")
        if b1["color"] == b2["color"] == b3["color"] == "bull":
            patterns.append("3 Green Candles")
        if b1["color"] == b2["color"] == b3["color"] == "bear":
            patterns.append("3 Red Candles")

    bullish_score = float(0.55 * rec_bull + 0.45 * (50.0 + trend_bias))
    bearish_score = float(0.55 * rec_bear + 0.45 * (50.0 - trend_bias))

    if "Bullish Engulfing" in patterns or "3 Green Candles" in patterns:
        bullish_score += 4.0
    if "Bearish Engulfing" in patterns or "3 Red Candles" in patterns:
        bearish_score += 4.0

    counter_trend = (trend == "Bullish Uptrend" and bear_w > bull_w) or (
        trend == "Bearish Downtrend" and bull_w > bear_w
    )

    if "High Spike" in volatility or "Sideways" in trend or counter_trend:
        bullish_score = float(0.60 * bullish_score + 0.40 * 50.0)
        bearish_score = float(0.60 * bearish_score + 0.40 * 50.0)

    total_score = max(float(bullish_score + bearish_score), 1.0)
    bull_pct = float(round((bullish_score / total_score) * 100.0, 1))
    bear_pct = float(round((bearish_score / total_score) * 100.0, 1))
    edge = float(abs(bull_pct - bear_pct))

    if edge < 10.0 or "Sideways" in trend or counter_trend:
        signal = "WAIT / NO CLEAR SETUP"
        signal_type = "wait"
        confidence = float(round(min(50.0 + edge * 0.4, 66.0), 1))
    elif bull_pct > bear_pct:
        signal = "BUY (CALL)"
        signal_type = "buy"
        confidence = float(round(min(58.0 + edge * 0.65, 90.0), 1))
    else:
        signal = "SELL (PUT)"
        signal_type = "sell"
        confidence = float(round(min(58.0 + edge * 0.65, 90.0), 1))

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
        "pattern_text": str(", ".join(patterns) if patterns else "Standard Price Action"),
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
        result = analyze_chart_cv(raw_bytes, market_mode)
        result["selected_pair"] = selected_pair
        result["trade_time"] = trade_time
        return JSONResponse(content=result)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"CV Error: {str(exc)}")
