import os
import io
import hmac
import hashlib
import time
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Header
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from PIL import Image
import numpy as np
import cv2
import feedparser

app = FastAPI(title="TSM TRADER 99 // Cyber Quant Engine")

os.makedirs("static", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")

APP_PASSWORD = os.environ.get("APP_PASSWORD", "tsm99")

# Live synced payouts store: { "OTC": { pair: {payout_1m, payout_5m, change_24h, ts} }, "REAL": {...} }
LIVE_PAYOUTS = {"OTC": {}, "REAL": {}}
SYNC_TTL_SECONDS = 300  # 5 minutes freshness window

OTC_PAIRS = [
    "USD/COP (OTC)", "USD/BDT (OTC)", "AUD/CHF (OTC)", "EUR/GBP (OTC)",
    "GBP/AUD (OTC)", "USD/PKR (OTC)", "CAD/CHF (OTC)", "EUR/NZD (OTC)",
    "GBP/CAD (OTC)", "NZD/CAD (OTC)", "GBP/JPY (OTC)", "USD/ARS (OTC)",
    "USD/BRL (OTC)", "USD/MXN (OTC)", "USD/INR (OTC)", "USD/TRY (OTC)",
    "USD/NGN (OTC)", "USD/PHP (OTC)", "USD/VND (OTC)", "USD/EGP (OTC)",
    "USD/IDR (OTC)", "USD/MYR (OTC)", "USD/THB (OTC)", "USD/ZAR (OTC)",
    "USD/DZD (OTC)", "EUR/USD (OTC)", "GBP/USD (OTC)", "USD/JPY (OTC)",
    "AUD/USD (OTC)", "USD/CAD (OTC)", "USD/CHF (OTC)", "NZD/USD (OTC)",
    "EUR/JPY (OTC)", "EUR/AUD (OTC)", "EUR/CAD (OTC)", "EUR/CHF (OTC)",
    "GBP/CHF (OTC)", "AUD/CAD (OTC)", "AUD/JPY (OTC)", "AUD/NZD (OTC)",
    "CAD/JPY (OTC)", "NZD/JPY (OTC)", "CHF/JPY (OTC)", "USD/SGD (OTC)",
    "USD/HKD (OTC)", "USD/KRW (OTC)", "USD/CNH (OTC)", "EUR/TRY (OTC)",
]
OTC_PAIRS = [p for p in dict.fromkeys(OTC_PAIRS) if p.endswith("(OTC)")]

REAL_PAIRS = [
    "EUR/USD", "GBP/USD", "USD/JPY", "USD/CHF", "AUD/USD", "USD/CAD",
    "NZD/USD", "EUR/GBP", "EUR/JPY", "GBP/JPY", "AUD/JPY", "CAD/JPY",
    "CHF/JPY", "NZD/JPY", "EUR/AUD", "EUR/CAD", "EUR/CHF", "EUR/NZD",
    "GBP/AUD", "GBP/CAD", "GBP/CHF", "GBP/NZD", "AUD/CAD", "AUD/CHF",
    "AUD/NZD", "CAD/CHF", "NZD/CAD", "NZD/CHF", "USD/SGD", "USD/HKD",
    "USD/MXN", "USD/ZAR", "USD/TRY", "USD/NOK", "USD/SEK", "USD/DKK",
    "USD/PLN", "USD/HUF", "USD/CZK", "EUR/NOK", "EUR/SEK", "EUR/PLN",
    "GBP/NOK", "GBP/SEK", "USD/CNH", "USD/INR", "USD/BRL",
]
REAL_PAIRS = list(dict.fromkeys(REAL_PAIRS))

CCY_TO_FLAG = {
    "USD": "us", "EUR": "eu", "GBP": "gb", "JPY": "jp", "AUD": "au",
    "CAD": "ca", "CHF": "ch", "NZD": "nz", "COP": "co", "BDT": "bd",
    "PKR": "pk", "ARS": "ar", "BRL": "br", "MXN": "mx", "INR": "in",
    "TRY": "tr", "NGN": "ng", "PHP": "ph", "VND": "vn", "EGP": "eg",
    "IDR": "id", "MYR": "my", "THB": "th", "ZAR": "za", "DZD": "dz",
    "SGD": "sg", "HKD": "hk", "KRW": "kr", "CNH": "cn", "NOK": "no",
    "SEK": "se", "DKK": "dk", "PLN": "pl", "HUF": "hu", "CZK": "cz",
}


def pair_flags(pair_name: str):
    clean = pair_name.replace("(OTC)", "").strip()
    parts = clean.split("/")
    base = parts[0].strip() if len(parts) > 0 else "USD"
    quote = parts[1].strip() if len(parts) > 1 else "USD"
    return CCY_TO_FLAG.get(base, "un"), CCY_TO_FLAG.get(quote, "un")


def build_market_rows(mode: str):
    pairs = OTC_PAIRS if mode == "OTC" else REAL_PAIRS
    bucket = int(time.time() // 30)
    now_ts = time.time()
    synced_map = LIVE_PAYOUTS.get(mode, {})
    rows = []

    for idx, pair in enumerate(pairs):
        live_entry = synced_map.get(pair)
        is_live = bool(live_entry and (now_ts - live_entry.get("ts", 0)) <= SYNC_TTL_SECONDS)

        if is_live:
            payout_1m = int(live_entry["payout_1m"])
            payout_5m = int(live_entry.get("payout_5m", payout_1m))
            change_pct = float(live_entry.get("change_24h", 0.0))
            source_type = "LIVE_QUOTEX"
        else:
            digest = hashlib.md5(f"{mode}:{pair}:{bucket}".encode()).hexdigest()
            val_int = int(digest[:4], 16)
            delta_int = int(digest[4:8], 16)
            payout_1m = (80 + (val_int % 16)) if mode == "OTC" else (78 + (val_int % 15))
            payout_5m = min(96, payout_1m + (1 if (val_int % 3) == 0 else 0))
            change_pct = round(((delta_int % 560) - 280) / 100.0, 2)
            source_type = "ESTIMATED"

        f1, f2 = pair_flags(pair)
        rows.append({
            "id": idx,
            "pair": pair,
            "flag1": f1,
            "flag2": f2,
            "payout_1m": payout_1m,
            "payout_5m": payout_5m,
            "change_24h": change_pct,
            "source": source_type,
        })
    return rows


class AuthRequest(BaseModel):
    password: str


class SyncItem(BaseModel):
    pair: str
    payout_1m: int
    payout_5m: int | None = None
    change_24h: float = 0.0


class SyncRequest(BaseModel):
    mode: str = "OTC"
    items: list[SyncItem]


def verify_key(key: str | None):
    if not key or not hmac.compare_digest(key, APP_PASSWORD):
        raise HTTPException(status_code=401, detail="Invalid Access Key")


@app.get("/")
def serve_home():
    return FileResponse("static/index.html")


@app.post("/api/auth")
def authenticate(payload: AuthRequest):
    if hmac.compare_digest(payload.password, APP_PASSWORD):
        return {"status": "ok", "token": APP_PASSWORD}
    raise HTTPException(status_code=401, detail="ACCESS DENIED // Invalid Password")


@app.post("/api/sync-payouts")
def sync_payouts(payload: SyncRequest, x_access_key: str | None = Header(default=None)):
    verify_key(x_access_key)
    mode = payload.mode.upper()
    if mode not in ("OTC", "REAL"):
        raise HTTPException(status_code=400, detail="Mode must be OTC or REAL")

    now_ts = time.time()
    updated = 0
    for item in payload.items:
        clean_pair = item.pair.strip()
        if not clean_pair:
            continue
        target_mode = "OTC" if "(OTC)" in clean_pair.upper() else mode
        if target_mode == "OTC" and "(OTC)" not in clean_pair.upper():
            clean_pair = f"{clean_pair} (OTC)"

        if target_mode == "OTC" and clean_pair not in OTC_PAIRS:
            OTC_PAIRS.append(clean_pair)
        elif target_mode == "REAL" and clean_pair not in REAL_PAIRS:
            REAL_PAIRS.append(clean_pair)

        LIVE_PAYOUTS[target_mode][clean_pair] = {
            "payout_1m": max(1, min(100, int(item.payout_1m))),
            "payout_5m": max(1, min(100, int(item.payout_5m if item.payout_5m is not None else item.payout_1m))),
            "change_24h": float(item.change_24h),
            "ts": now_ts,
        }
        updated += 1

    return {"ok": True, "synced_count": updated}


@app.get("/api/markets")
def get_markets(mode: str = "OTC", x_access_key: str | None = Header(default=None)):
    verify_key(x_access_key)
    normalized = mode.upper()
    if normalized not in ("OTC", "REAL"):
        raise HTTPException(status_code=400, detail="Mode must be OTC or REAL")

    synced_map = LIVE_PAYOUTS.get(normalized, {})
    now_ts = time.time()
    live_count = sum(1 for v in synced_map.values() if (now_ts - v.get("ts", 0)) <= SYNC_TTL_SECONDS)

    return {
        "mode": normalized,
        "count": len(OTC_PAIRS if normalized == "OTC" else REAL_PAIRS),
        "live_synced_count": live_count,
        "pairs": build_market_rows(normalized),
    }


@app.get("/api/news")
def get_high_impact_news(x_access_key: str | None = Header(default=None)):
    verify_key(x_access_key)
    try:
        feed = feedparser.parse("https://nfs.faireconomy.media/ff_calendar_thisweek.xml")
        high_impact_items = []
        for entry in getattr(feed, "entries", []):
            title = entry.get("title", "")
            summary = entry.get("summary", "")
            combined = f"{title} {summary}".lower()
            if "high" in combined:
                high_impact_items.append(title)
        return {"ok": True, "items": high_impact_items[:4]}
    except Exception:
        return {"ok": False, "items": []}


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
    uint_mask = (mask.astype(np.uint8)) * 255
    num_labels, _, stats, centroids = cv2.connectedComponentsWithStats(uint_mask)
    bars = []
    for i in range(1, num_labels):
        x, y, w, h, area = stats[i]
        if area >= min_area and h >= 4:
            bars.append({
                "x": int(x), "y": int(y), "w": int(w), "h": int(h),
                "area": int(area), "cx": float(centroids[i][0]), "cy": float(centroids[i][1]),
            })
    bars.sort(key=lambda item: item["cx"])
    return bars


def detect_structure_and_patterns(chart_rgb):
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


def compute_signal_result(image_array, market_mode, selected_pair="N/A"):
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
        signal_type = "wait"
    elif diff > 4.0 and rec_bear < 62.0:
        signal = "BUY (CALL)"
        confidence = round(min(max(55.0 + abs(diff) * 1.1, 56.0), 86.0), 1)
        signal_type = "buy"
    elif diff < -4.0 and rec_bull < 62.0:
        signal = "SELL (PUT)"
        confidence = round(min(max(55.0 + abs(diff) * 1.1, 56.0), 86.0), 1)
        signal_type = "sell"
    else:
        signal = "WAIT / MIXED MOMENTUM"
        confidence = round(max(50.0, 62.0 - abs(diff)), 1)
        signal_type = "wait"

    return {
        "market_mode": market_mode,
        "selected_pair": selected_pair,
        "signal": signal,
        "confidence": confidence,
        "signal_type": signal_type,
        "bullish_score": round(bullish_score, 1),
        "bearish_score": round(bearish_score, 1),
        "trend": trend,
        "volatility": volatility,
        "bar_count": bar_count,
        "pattern_text": pattern_text,
        "rec_bull": round(rec_bull, 1),
        "rec_bear": round(rec_bear, 1),
    }


@app.post("/api/analyze")
async def analyze_image(
    file: UploadFile = File(...),
    market_mode: str = Form("OTC"),
    selected_pair: str = Form("N/A"),
    x_access_key: str | None = Header(default=None),
):
    verify_key(x_access_key)
    try:
        contents = await file.read()
        image = Image.open(io.BytesIO(contents)).convert("RGB")
        image_array = np.array(image)
        return compute_signal_result(image_array, market_mode.upper(), selected_pair)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Image processing failed: {str(e)}")
