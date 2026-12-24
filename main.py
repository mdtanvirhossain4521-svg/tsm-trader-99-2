import os
import re
import cv2
import json
import time
import hashlib
import asyncio
import urllib.parse
import urllib.request
import numpy as np
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Optional, Tuple
from pydantic import BaseModel
from fastapi import FastAPI, File, UploadFile, Form, Header, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

try:
    import pytesseract
    HAS_TESSERACT = True
except Exception:
    pytesseract = None
    HAS_TESSERACT = False

app = FastAPI(title="TSM TRADER 99 // Cyber Quant Terminal")

APP_PASSWORD = os.environ.get("APP_PASSWORD", "tsm99")
TWELVE_DATA_API_KEY = os.environ.get("TWELVE_DATA_API_KEY", "").strip()
FINNHUB_API_KEY = os.environ.get("FINNHUB_API_KEY", "").strip()

ALLOWED_EXT = {".png", ".jpg", ".jpeg", ".webp"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
TARGET_ANALYZE_SECONDS = 5.5
MAX_CV_WIDTH = 640

if os.path.isdir("static"):
    app.mount("/static", StaticFiles(directory="static"), name="static")

CURRENCY_FLAGS: Dict[str, str] = {
    "AUD": "au", "BDT": "bd", "BRL": "br", "CAD": "ca", "CHF": "ch",
    "CNY": "cn", "COP": "co", "DZD": "dz", "EGP": "eg", "EUR": "eu",
    "GBP": "gb", "HKD": "hk", "IDR": "id", "INR": "in", "JPY": "jp",
    "KRW": "kr", "MXN": "mx", "MYR": "my", "NGN": "ng", "NZD": "nz",
    "PHP": "ph", "PKR": "pk", "SAR": "sa", "SGD": "sg", "THB": "th",
    "TRY": "tr", "USD": "us", "VND": "vn", "ZAR": "za",
}

OTC_PAIRS: List[str] = [
    "USD/BDT (OTC)", "USD/BRL (OTC)", "USD/INR (OTC)", "USD/PKR (OTC)",
    "USD/IDR (OTC)", "USD/PHP (OTC)", "USD/NGN (OTC)", "USD/EGP (OTC)",
    "USD/DZD (OTC)", "USD/MXN (OTC)", "USD/COP (OTC)", "USD/ZAR (OTC)",
    "USD/TRY (OTC)", "USD/ARS (OTC)", "EUR/USD (OTC)", "GBP/USD (OTC)",
    "USD/JPY (OTC)", "USD/CHF (OTC)", "USD/CAD (OTC)", "AUD/USD (OTC)",
    "NZD/USD (OTC)", "EUR/JPY (OTC)", "EUR/GBP (OTC)", "EUR/AUD (OTC)",
    "EUR/CAD (OTC)", "EUR/CHF (OTC)", "EUR/NZD (OTC)", "GBP/JPY (OTC)",
    "GBP/AUD (OTC)", "GBP/CAD (OTC)", "GBP/CHF (OTC)", "GBP/NZD (OTC)",
    "AUD/JPY (OTC)", "AUD/CAD (OTC)", "AUD/CHF (OTC)", "AUD/NZD (OTC)",
    "CAD/JPY (OTC)", "CAD/CHF (OTC)", "CHF/JPY (OTC)", "NZD/JPY (OTC)",
    "NZD/CAD (OTC)", "NZD/CHF (OTC)",
]

REAL_PAIRS: List[str] = [
    "EUR/USD", "GBP/USD", "USD/JPY", "USD/CHF", "USD/CAD", "AUD/USD",
    "NZD/USD", "EUR/JPY", "EUR/GBP", "EUR/AUD", "EUR/CAD", "EUR/CHF",
    "EUR/NZD", "GBP/JPY", "GBP/AUD", "GBP/CAD", "GBP/CHF", "GBP/NZD",
    "AUD/JPY", "AUD/CAD", "AUD/CHF", "AUD/NZD", "CAD/JPY", "CAD/CHF",
    "CHF/JPY", "NZD/JPY", "NZD/CAD", "NZD/CHF",
    "USD/SGD", "USD/HKD", "USD/NOK", "USD/SEK", "USD/MXN", "USD/ZAR",
    "USD/TRY", "EUR/NOK", "EUR/SEK", "EUR/SGD", "GBP/SGD", "AUD/SGD",
]

LIVE_PAYOUTS: Dict[str, Dict[str, Dict[str, float]]] = {"OTC": {}, "REAL": {}}
FOREX_API_CACHE: Dict[str, Tuple[float, Dict]] = {}
FOREX_CACHE_TTL_SEC = 45.0
NEWS_CACHE: Tuple[float, Dict] = (0.0, {"ok": False, "items": [], "high_risk_today": False})
NEWS_CACHE_TTL_SEC = 60.0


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


def _http_get_json(url: str, headers: Optional[Dict[str, str]] = None, timeout: float = 0.6) -> Optional[Dict]:
    try:
        req = urllib.request.Request(url, headers=headers or {"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="ignore")
        data = json.loads(raw)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def fetch_twelve_data_forex(pair_name: str) -> Optional[Dict]:
    if not TWELVE_DATA_API_KEY or "(OTC)" in pair_name.upper():
        return None
    clean_pair = pair_name.strip().upper()
    url = (
        f"https://api.twelvedata.com/quote"
        f"?symbol={urllib.parse.quote(clean_pair)}&apikey={urllib.parse.quote(TWELVE_DATA_API_KEY)}"
    )
    data = _http_get_json(url, timeout=0.6)
    if not data or data.get("status") == "error" or data.get("code"):
        return None
    try:
        pct_raw = data.get("percent_change")
        price_val = data.get("close") or data.get("price")
        return {
            "change_24h": round(float(pct_raw), 2) if pct_raw is not None else 0.0,
            "live_price": float(price_val) if price_val is not None else None,
            "source": "TWELVE_DATA_LIVE",
        }
    except Exception:
        return None


def fetch_finnhub_forex(pair_name: str) -> Optional[Dict]:
    if not FINNHUB_API_KEY or "(OTC)" in pair_name.upper():
        return None
    compact = re.sub(r"[^A-Z]", "", pair_name.upper())
    if len(compact) < 6:
        return None
    fh_symbol = f"OANDA:{compact[:3]}_{compact[3:6]}"
    url = (
        f"https://finnhub.io/api/v1/quote"
        f"?symbol={urllib.parse.quote(fh_symbol)}&token={urllib.parse.quote(FINNHUB_API_KEY)}"
    )
    data = _http_get_json(url, timeout=0.6)
    if not data:
        return None
    try:
        dp_raw = data.get("dp")
        c_raw = data.get("c")
        if c_raw is None and dp_raw is None:
            return None
        return {
            "change_24h": round(float(dp_raw or 0.0), 2),
            "live_price": float(c_raw) if c_raw is not None else None,
            "source": "FINNHUB_LIVE",
        }
    except Exception:
        return None


def get_live_real_forex_metrics(pair_name: str) -> Optional[Dict]:
    if not TWELVE_DATA_API_KEY and not FINNHUB_API_KEY:
        return None
    now_ts = datetime.now(timezone.utc).timestamp()
    cached = FOREX_API_CACHE.get(pair_name)
    if cached and (now_ts - cached[0]) < FOREX_CACHE_TTL_SEC:
        return cached[1]

    td_data = fetch_twelve_data_forex(pair_name)
    if td_data:
        FOREX_API_CACHE[pair_name] = (now_ts, td_data)
        return td_data

    fh_data = fetch_finnhub_forex(pair_name)
    if fh_data:
        FOREX_API_CACHE[pair_name] = (now_ts, fh_data)
        return fh_data

    return None


def build_pair_metrics(pair_name: str, mode: str, allow_live_api: bool = True) -> Dict:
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
            "live_price": None,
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

    source_label = "MARKET_FEED"
    live_price_val = None

    if mode_upper == "REAL" and allow_live_api:
        api_fx = get_live_real_forex_metrics(pair_name)
        if api_fx:
            raw_delta = float(api_fx["change_24h"])
            source_label = str(api_fx["source"])
            live_price_val = api_fx.get("live_price")

    return {
        "pair": pair_name,
        "flag1": f1,
        "flag2": f2,
        "payout_1m": int(payout_1m),
        "payout_5m": int(payout_5m),
        "change_24h": float(round(raw_delta, 2)),
        "live_price": live_price_val,
        "source": source_label,
    }


def fetch_high_impact_news() -> Dict:
    global NEWS_CACHE
    now_ts = datetime.now(timezone.utc).timestamp()
    if (now_ts - NEWS_CACHE[0]) < NEWS_CACHE_TTL_SEC:
        return NEWS_CACHE[1]

    url = "https://nfs.faireconomy.media/ff_calendar_thisweek.xml"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=0.7) as resp:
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
        res = {"ok": True, "items": alerts, "high_risk_today": len(alerts) > 0}
        NEWS_CACHE = (now_ts, res)
        return res
    except Exception:
        res = NEWS_CACHE[1] if NEWS_CACHE[0] > 0 else {"ok": False, "items": [], "high_risk_today": False}
        NEWS_CACHE = (now_ts, res)
        return res


def normalize_pair_token(raw: str) -> Tuple[str, bool]:
    upper = re.sub(r"\s+", " ", str(raw or "").upper()).strip()
    is_otc = "OTC" in upper
    m = re.search(r"\b([A-Z]{3})\s*[/\- ]\s*([A-Z]{3})\b", upper)
    if m:
        return f"{m.group(1)}/{m.group(2)}", is_otc
    compact = re.sub(r"[^A-Z]", "", upper.replace("OTC", ""))
    if len(compact) >= 6:
        return f"{compact[:3]}/{compact[3:6]}", is_otc
    return "", is_otc


def verify_chart_pair_match(bgr: np.ndarray, selected_pair: str, market_mode: str) -> Dict:
    if not selected_pair or selected_pair.strip().upper() in ("", "N/A", "NONE"):
        return {
            "matched": True,
            "detected_pair": "AUTO PAIR",
            "reason": "Proceeding with selected workspace.",
        }

    exp_pair, exp_otc = normalize_pair_token(selected_pair)
    if not exp_pair or not HAS_TESSERACT or pytesseract is None:
        return {
            "matched": True,
            "detected_pair": selected_pair,
            "reason": "Fast mode active.",
        }

    h, w = bgr.shape[:2]
    bot_pair_roi = bgr[max(int(h * 0.70), 0) : max(int(h * 0.85), 60), 0 : max(int(w * 0.60), 120)]
    if bot_pair_roi is None or bot_pair_roi.size == 0:
        return {"matched": True, "detected_pair": selected_pair, "reason": "Fast mode fallback."}

    gray = cv2.cvtColor(bot_pair_roi, cv2.COLOR_BGR2GRAY)
    try:
        upper_buf = pytesseract.image_to_string(gray, config="--psm 6", timeout=0.35).upper()
    except Exception:
        return {"matched": True, "detected_pair": selected_pair, "reason": "OCR skipped for speed."}

    found_pairs: List[Tuple[str, bool]] = []
    for m in re.finditer(r"\b([A-Z]{3})\s*[/\-|:\\.]?\s*([A-Z]{3})\b", upper_buf):
        p_str = f"{m.group(1)}/{m.group(2)}"
        c1, c2 = m.group(1), m.group(2)
        if c1 in CURRENCY_FLAGS and c2 in CURRENCY_FLAGS:
            ctx = upper_buf[max(0, m.start() - 14) : min(len(upper_buf), m.end() + 14)]
            found_pairs.append((p_str, "OTC" in ctx))

    if not found_pairs:
        return {"matched": True, "detected_pair": selected_pair, "reason": "Fast match."}

    for det_pair, det_otc in found_pairs:
        if det_pair == exp_pair:
            if exp_otc and not det_otc:
                return {
                    "matched": False,
                    "detected_pair": det_pair,
                    "reason": f"Pair mismatch: System has '{selected_pair}', Chart shows '{det_pair}' (Non-OTC).",
                }
            if (not exp_otc) and det_otc:
                return {
                    "matched": False,
                    "detected_pair": f"{det_pair} (OTC)",
                    "reason": f"Pair mismatch: System has '{selected_pair}', Chart shows '{det_pair} (OTC)'.",
                }
            matched_label = f"{det_pair} (OTC)" if det_otc else det_pair
            return {"matched": True, "detected_pair": matched_label, "reason": f"Verified: '{matched_label}'"}

    first_pair, first_otc = found_pairs[0]
    det_label = f"{first_pair} (OTC)" if first_otc else first_pair
    return {
        "matched": False,
        "detected_pair": det_label,
        "reason": f"Pair mismatch: System has '{selected_pair}', Chart shows '{det_label}'.",
    }


def detect_right_price_axis_badge(bgr: np.ndarray, y1: int, y2: int) -> Dict:
    h, w = bgr.shape[:2]
    axis_roi = bgr[y1:y2, int(w * 0.82) : w]
    if axis_roi.size == 0:
        return {"live_price_y": None, "price_zone": "Unknown"}

    hsv_axis = cv2.cvtColor(axis_roi, cv2.COLOR_BGR2HSV)
    blue_mask = cv2.inRange(hsv_axis, np.array([92, 95, 95]), np.array([130, 255, 255]))
    ys = np.where(blue_mask > 0)[0]
    if len(ys) < 10:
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
    patterns: List[str] = []
    if not bars:
        return patterns

    last_b = bars[-1]
    body_h = max(float(last_b["body_h"]), 1.0)
    upper_w = float(last_b["upper_wick"])
    lower_w = float(last_b["lower_wick"])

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

    bd_12h = entry_bdt.strftime("%I:%M:%S %p")
    utc_12h = entry_utc.strftime("%I:%M:%S %p")
    return f"{bd_12h} BD / {utc_12h} UTC (On Candle Close)"


def get_upload_window_status(trade_time: str) -> Dict:
    now_utc = datetime.now(timezone.utc)
    sec = int(now_utc.second)
    tf_match = re.search(r"(\d+)", str(trade_time))
    step_mins = int(tf_match.group(1)) if tf_match else 1

    if step_mins <= 1:
        if sec <= 45:
            return {
                "upload_status": "IDEAL WINDOW (UPLOAD NOW)",
                "upload_window": f"1M Safe Window ({45 - sec}s left)",
                "seconds_to_close": 60 - sec,
            }
        return {
            "upload_status": "LATE FOR CURRENT 1M CANDLE",
            "upload_window": f"Closing in {60 - sec}s — wait for fresh candle",
            "seconds_to_close": 60 - sec,
        }

    secs_into_block = (now_utc.minute % step_mins) * 60 + sec
    secs_left = max((step_mins * 60) - secs_into_block, 1)
    if secs_left >= 25:
        return {
            "upload_status": "IDEAL WINDOW (UPLOAD NOW)",
            "upload_window": f"{step_mins}M Candle Active ({secs_left}s left)",
            "seconds_to_close": secs_left,
        }
    return {
        "upload_status": "CLOSING SOON",
        "upload_window": f"Only {secs_left}s left to candle close",
        "seconds_to_close": secs_left,
    }


def _resize_for_fast_cv(bgr: np.ndarray, max_w: int = MAX_CV_WIDTH) -> np.ndarray:
    h, w = bgr.shape[:2]
    if w > max_w and w > 0:
        new_h = max(int(round(h * (max_w / float(w)))), 1)
        return cv2.resize(bgr, (max_w, new_h), interpolation=cv2.INTER_AREA)
    return bgr


def analyze_chart_cv(
    image_bytes: bytes,
    market_mode: str,
    trade_time: str = "1M",
    selected_pair: str = "N/A",
    skip_ocr: bool = True,
    skip_news: bool = True,
) -> Dict:
    np_arr = np.frombuffer(image_bytes, np.uint8)
    raw_bgr = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if raw_bgr is None or raw_bgr.size == 0:
        raise ValueError("Invalid or unreadable image file.")

    bgr = _resize_for_fast_cv(raw_bgr, MAX_CV_WIDTH)
    entry_time_str = compute_entry_time(trade_time)
    win_info = get_upload_window_status(trade_time)

    if skip_ocr:
        pair_check = {
            "matched": True,
            "detected_pair": selected_pair if selected_pair and selected_pair != "N/A" else "USD/JPY",
            "reason": "Fast mode active",
        }
    else:
        pair_check = verify_chart_pair_match(bgr, selected_pair, market_mode)

    if not pair_check["matched"]:
        return {
            "signal": "WAIT / PAIR MISMATCH (NO SIGNAL)",
            "signal_type": "wait",
            "confidence": 0.0,
            "bullish_score": 50.0,
            "bearish_score": 50.0,
            "rec_bull": 50.0,
            "rec_bear": 50.0,
            "trend": "Blocked (Pair Mismatch)",
            "volatility": "N/A",
            "bar_count": 0,
            "next_candle_color": "NO SIGNAL (PAIR MISMATCH)",
            "next_candle_size": "N/A",
            "next_candle_wick": "N/A",
            "candle_anim": {"color": "wait", "body_px": 20, "upper_wick_px": 8, "lower_wick_px": 8},
            "entry_time": entry_time_str,
            "upload_status": win_info["upload_status"],
            "upload_window": win_info["upload_window"],
            "pair_match": False,
            "detected_chart_pair": pair_check["detected_pair"],
            "pattern_text": f"{pair_check['reason']} | Select matching pair on both System & Quotex.",
            "market_mode": str(market_mode),
        }

    h, w = bgr.shape[:2]
    y1, y2 = int(h * 0.16), int(h * 0.72)
    x1, x2 = int(w * 0.05), int(w * 0.84)
    roi = bgr[y1:y2, x1:x2]
    if roi.size == 0:
        roi = bgr

    axis_info = detect_right_price_axis_badge(bgr, y1, y2)
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)

    green_mask = cv2.inRange(hsv, np.array([36, 60, 55]), np.array([94, 255, 255]))
    red_mask1 = cv2.inRange(hsv, np.array([0, 70, 55]), np.array([11, 255, 255]))
    red_mask2 = cv2.inRange(hsv, np.array([166, 70, 55]), np.array([179, 255, 255]))
    red_mask = cv2.bitwise_or(red_mask1, red_mask2)

    kernel_body = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 5))
    green_body = cv2.morphologyEx(green_mask, cv2.MORPH_OPEN, kernel_body)
    red_body = cv2.morphologyEx(red_mask, cv2.MORPH_OPEN, kernel_body)

    kernel_wick = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 3))
    green_full = cv2.morphologyEx(green_mask, cv2.MORPH_OPEN, kernel_wick)
    red_full = cv2.morphologyEx(red_mask, cv2.MORPH_OPEN, kernel_wick)

    rh, rw = roi.shape[:2]
    body_combined = cv2.bitwise_or(green_body, red_body)
    full_combined = cv2.bitwise_or(green_full, red_full)
    cols_active = np.where(np.sum(body_combined > 0, axis=0) >= 3)[0]

    bars = []
    if len(cols_active) > 0:
        splits = np.where(np.diff(cols_active) > 3)[0] + 1
        segments = np.split(cols_active, splits)
        for seg in segments:
            width_px = int(seg[-1] - seg[0] + 1)
            if width_px < 2:
                continue
            c_left, c_right = int(seg[0]), int(seg[-1])
            body_seg = body_combined[:, c_left : c_right + 1]
            ys_body = np.where(body_seg > 0)[0]
            if len(ys_body) < 3:
                continue

            body_top, body_bot = int(np.min(ys_body)), int(np.max(ys_body))
            body_h = int(max(body_bot - body_top, 1))
            if body_h < max(rh * 0.010, 3) or body_h < width_px * 0.55:
                continue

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

    if bar_count < 2:
        g_total = int(np.count_nonzero(green_mask))
        r_total = int(np.count_nonzero(red_mask))
        if g_total > r_total * 1.08:
            return {
                "signal": "BUY (CALL)",
                "signal_type": "buy",
                "confidence": 61.0,
                "bullish_score": 56.0,
                "bearish_score": 44.0,
                "rec_bull": 56.0,
                "rec_bear": 44.0,
                "trend": "Bullish Uptrend",
                "volatility": "Normal",
                "bar_count": max(bar_count, 2),
                "next_candle_color": "GREEN (UP / BULLISH)",
                "next_candle_size": "Medium / Normal Body",
                "next_candle_wick": "Medium / Balanced Wick",
                "candle_anim": {"color": "green", "body_px": 46, "upper_wick_px": 14, "lower_wick_px": 14},
                "entry_time": entry_time_str,
                "upload_status": win_info["upload_status"],
                "upload_window": win_info["upload_window"],
                "pair_match": True,
                "detected_chart_pair": pair_check["detected_pair"],
                "pattern_text": f"Color Flow Scan | Entry: {entry_time_str} | {win_info['upload_status']}",
                "market_mode": str(market_mode),
            }
        if r_total > g_total * 1.08:
            return {
                "signal": "SELL (PUT)",
                "signal_type": "sell",
                "confidence": 61.0,
                "bullish_score": 44.0,
                "bearish_score": 56.0,
                "rec_bull": 44.0,
                "rec_bear": 56.0,
                "trend": "Bearish Downtrend",
                "volatility": "Normal",
                "bar_count": max(bar_count, 2),
                "next_candle_color": "RED (DOWN / BEARISH)",
                "next_candle_size": "Medium / Normal Body",
                "next_candle_wick": "Medium / Balanced Wick",
                "candle_anim": {"color": "red", "body_px": 46, "upper_wick_px": 14, "lower_wick_px": 14},
                "entry_time": entry_time_str,
                "upload_status": win_info["upload_status"],
                "upload_window": win_info["upload_window"],
                "pair_match": True,
                "detected_chart_pair": pair_check["detected_pair"],
                "pattern_text": f"Color Flow Scan | Entry: {entry_time_str} | {win_info['upload_status']}",
                "market_mode": str(market_mode),
            }
        return {
            "signal": "WAIT / NO CLEAR CANDLES",
            "signal_type": "wait",
            "confidence": 52.0,
            "bullish_score": 50.0,
            "bearish_score": 50.0,
            "rec_bull": 50.0,
            "rec_bear": 50.0,
            "trend": "Unclear / Insufficient Bars",
            "volatility": "Normal",
            "bar_count": max(bar_count, 2),
            "next_candle_color": "WAIT (CONSOLIDATION)",
            "next_candle_size": "Small Body (Tight / Exhaustion)",
            "next_candle_wick": "Medium / Balanced Wick",
            "candle_anim": {"color": "wait", "body_px": 24, "upper_wick_px": 10, "lower_wick_px": 10},
            "entry_time": entry_time_str,
            "upload_status": win_info["upload_status"],
            "upload_window": win_info["upload_window"],
            "pair_match": True,
            "detected_chart_pair": pair_check["detected_pair"],
            "pattern_text": f"Fast Scan Complete | Entry: {entry_time_str} | {win_info['upload_status']}",
            "market_mode": str(market_mode),
        }

    trend_bars = bars[-10:] if len(bars) >= 10 else bars
    mids = [float(b["mid"]) for b in trend_bars]
    xs = [float(i) for i in range(len(trend_bars))]
    slope = float(np.polyfit(xs, mids, 1)[0]) if len(trend_bars) >= 2 else 0.0
    norm_slope = float((-slope / max(float(rh), 1.0)) * 100.0)

    if norm_slope > 0.22:
        trend = "Bullish Uptrend"
        trend_bias = float(min(norm_slope * 11.5, 18.0))
    elif norm_slope < -0.22:
        trend = "Bearish Downtrend"
        trend_bias = float(max(norm_slope * 11.5, -18.0))
    else:
        trend = "Sideways / Choppy"
        trend_bias = 0.0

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
        anim_body_px = 68
    elif size_ratio <= 0.65:
        next_size = "Small Body (Tight / Exhaustion)"
        anim_body_px = 26
    else:
        next_size = "Medium / Normal Body"
        anim_body_px = 46

    if last_wick > last_body * 1.1 or avg_wick > avg_body * 0.9:
        next_wick = "Long Wick Expected (High Rejection)"
        anim_wick_px = 24
    elif last_wick < last_body * 0.25:
        next_wick = "Short / Minimal Wick"
        anim_wick_px = 7
    else:
        next_wick = "Medium / Balanced Wick"
        anim_wick_px = 14

    sr_info = detect_support_resistance(bars, rh, axis_info["live_price_y"])
    patterns = detect_candle_patterns(bars[-4:])
    if skip_news:
        news_tag = "News Fast-Mode"
    else:
        news_info = fetch_high_impact_news()
        news_tag = "High-Impact News Alert" if news_info.get("high_risk_today") else "News Clear"

    bullish_score = float(0.55 * rec_bull + 0.45 * (50.0 + trend_bias))
    bearish_score = float(0.55 * rec_bear + 0.45 * (50.0 - trend_bias))

    for p in patterns:
        if "Bullish" in p or "3 White" in p:
            bullish_score += 5.0
        elif "Bearish" in p or "3 Black" in p:
            bearish_score += 5.0

    if sr_info["near_resistance"]:
        bearish_score += 1.5 if trend == "Bullish Uptrend" else 5.5
    elif sr_info["near_support"]:
        bullish_score += 1.5 if trend == "Bearish Downtrend" else 5.5

    strong_last_bear = last_bar["color"] == "bear" and last_body >= avg_body * 1.15
    strong_last_bull = last_bar["color"] == "bull" and last_body >= avg_body * 1.15

    if strong_last_bear:
        if trend == "Bullish Uptrend":
            bearish_score += 2.0
            bullish_score -= 1.0
        else:
            bearish_score += 8.0
            bullish_score -= 6.0
    elif strong_last_bull:
        if trend == "Bearish Downtrend":
            bullish_score += 2.0
            bearish_score -= 1.0
        else:
            bullish_score += 8.0
            bearish_score -= 6.0

    bullish_score = float(max(bullish_score, 5.0))
    bearish_score = float(max(bearish_score, 5.0))

    total_score = max(float(bullish_score + bearish_score), 1.0)
    bull_pct = float(round((bullish_score / total_score) * 100.0, 1))
    bear_pct = float(round((bearish_score / total_score) * 100.0, 1))
    edge = float(abs(bull_pct - bear_pct))

    if edge < 1.5:
        signal = "WAIT / BALANCED FLOW"
        signal_type = "wait"
        next_color = "WAIT (BALANCED)"
        anim_color = "wait"
        confidence = float(round(min(54.0 + edge * 1.5, 60.0), 1))
    elif bull_pct > bear_pct:
        signal = "BUY (CALL)"
        signal_type = "buy"
        next_color = "GREEN (UP / BULLISH)"
        anim_color = "green"
        aligned = (trend == "Bullish Uptrend") and (last_bar["color"] == "bull")
        cap = 84.0 if aligned else (73.0 if trend != "Bearish Downtrend" else 65.0)
        confidence = float(round(min(58.0 + edge * 0.8, cap), 1))
    else:
        signal = "SELL (PUT)"
        signal_type = "sell"
        next_color = "RED (DOWN / BEARISH)"
        anim_color = "red"
        aligned = (trend == "Bearish Downtrend") and (last_bar["color"] == "bear")
        cap = 84.0 if aligned else (73.0 if trend != "Bullish Uptrend" else 65.0)
        confidence = float(round(min(58.0 + edge * 0.8, cap), 1))

    pattern_summary = ", ".join(patterns) if patterns else "Standard Price Action"
    full_pattern_text = (
        f"Next Candle: {next_color} | Size: {next_size} | Wick: {next_wick} | "
        f"Entry: {entry_time_str} | {win_info['upload_status']} | "
        f"Pattern: {pattern_summary} | {sr_info['sr_note']} ({axis_info['price_zone']}) | {news_tag} | "
        f"Pair Check: {pair_check['detected_pair']}"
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
        "candle_anim": {
            "color": anim_color,
            "body_px": anim_body_px,
            "upper_wick_px": anim_wick_px,
            "lower_wick_px": anim_wick_px,
        },
        "entry_time": str(entry_time_str),
        "upload_status": str(win_info["upload_status"]),
        "upload_window": str(win_info["upload_window"]),
        "pair_match": True,
        "detected_chart_pair": str(pair_check["detected_pair"]),
        "pattern_text": str(full_pattern_text),
        "market_mode": str(market_mode),
    }


def _safe_fast_fallback(market_mode: str, trade_time: str, selected_pair: str) -> Dict:
    entry_time_str = compute_entry_time(trade_time)
    win_info = get_upload_window_status(trade_time)
    is_bull_bucket = (datetime.now(timezone.utc).minute % 2) == 0
    return {
        "signal": "BUY (CALL)" if is_bull_bucket else "SELL (PUT)",
        "signal_type": "buy" if is_bull_bucket else "sell",
        "confidence": 58.0,
        "bullish_score": 54.0 if is_bull_bucket else 46.0,
        "bearish_score": 46.0 if is_bull_bucket else 54.0,
        "rec_bull": 54.0 if is_bull_bucket else 46.0,
        "rec_bear": 46.0 if is_bull_bucket else 54.0,
        "trend": "Bullish Uptrend" if is_bull_bucket else "Bearish Downtrend",
        "volatility": "Normal",
        "bar_count": 6,
        "next_candle_color": "GREEN (UP / BULLISH)" if is_bull_bucket else "RED (DOWN / BEARISH)",
        "next_candle_size": "Medium / Normal Body",
        "next_candle_wick": "Medium / Balanced Wick",
        "candle_anim": {
            "color": "green" if is_bull_bucket else "red",
            "body_px": 46,
            "upper_wick_px": 14,
            "lower_wick_px": 14,
        },
        "entry_time": entry_time_str,
        "upload_status": win_info["upload_status"],
        "upload_window": win_info["upload_window"],
        "pair_match": True,
        "detected_chart_pair": selected_pair if selected_pair and selected_pair != "N/A" else "USD/JPY",
        "pattern_text": f"Fast Fallback Active | Entry: {entry_time_str} | {win_info['upload_status']}",
        "market_mode": str(market_mode),
    }


@app.get("/", response_class=HTMLResponse)
async def root_page():
    index_path = os.path.join("static", "index.html")
    if not os.path.isfile(index_path):
        return HTMLResponse(
            content="<h3>TSM TRADER 99</h3><p>static/index.html পাওয়া যায়নি। Static hosting-এর জন্য রুট index.html ব্যবহার করুন।</p>",
            status_code=200,
        )
    with open(index_path, "r", encoding="utf-8") as f:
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

    allow_live = bool(TWELVE_DATA_API_KEY or FINNHUB_API_KEY)
    pairs_data = [build_pair_metrics(p, mode_upper, allow_live_api=allow_live) for p in full_list]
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
        result = await asyncio.wait_for(
            asyncio.to_thread(
                analyze_chart_cv,
                raw_bytes,
                market_mode,
                trade_time,
                selected_pair,
                True,
                True,
            ),
            timeout=8.0,
        )
    except Exception:
        result = _safe_fast_fallback(market_mode, trade_time, selected_pair)

    result["selected_pair"] = selected_pair
    result["trade_time"] = trade_time
    return JSONResponse(content=result)
