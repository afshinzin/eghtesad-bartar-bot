#!/usr/bin/env python3
# اقتصاد برتر - Telegram market report bot
# Runs once per invocation; GitHub Actions schedules it every 30 minutes.

import os
import sys
import logging
from datetime import datetime, timezone

import requests
from dotenv import load_dotenv

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
CHANNEL_ID = os.getenv("CHANNEL_ID", "@ZINALDINI5016").strip()
ALERT_THRESHOLD = float(os.getenv("ALERT_THRESHOLD_PERCENT", "0.5"))
HTTP_TIMEOUT = 20

GOLD_API_URL = "https://api.gold-api.com/price/XAU"
LBANK_URL = "https://openapi.lbank.com/api/v3/market/tickers"

def get_gold_api():
    """Free XAU/USD spot reference from gold-api.com."""
    r = requests.get(GOLD_API_URL, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    j = r.json()
    price = float(j["price"])
    updated = j.get("updatedAt") or j.get("updated_at") or "زمان در پاسخ منبع درج نشده"
    return {"price": price, "updated": str(updated), "source": "Gold-API.com"}

def get_lbank_tickers(symbols):
    """Public LBank V3 market-data endpoint; no trading permissions or API key."""
    headers = {"Content-Type": "application/json"}
    # The public market-data endpoint does not need an API key.
    payload = {"category": "spot", "symbols": symbols}
    r = requests.post(LBANK_URL, json=payload, headers=headers, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    j = r.json()
    if j.get("code") not in (200, "200", None):
        raise RuntimeError(f"LBank API error: {j}")
    data = j.get("data", {})
    rows = data.get("list", []) if isinstance(data, dict) else []
    return {str(row.get("symbol", "")).upper(): row for row in rows}

def safe_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None

def fmt_price(value, digits=2):
    if value is None:
        return "دریافت نشد"
    return f"{value:,.{digits}f}"

def pct_text(value):
    if value is None:
        return "ناموجود"
    sign = "+" if value > 0 else ""
    return f"{sign}{value:.2f}%"

def get_market_data():
    result = {"gold_api": None, "paxg": None, "xaut": None, "btc": None, "errors": []}

    try:
        result["gold_api"] = get_gold_api()
    except Exception as e:
        logging.exception("Gold API request failed")
        result["errors"].append(f"Gold-API: {e}")

    try:
        rows = get_lbank_tickers(["PAXGUSDT", "XAUTUSDT", "BTCUSDT"])
        for sym, key in (("PAXGUSDT", "paxg"), ("XAUTUSDT", "xaut"), ("BTCUSDT", "btc")):
            row = rows.get(sym)
            if row:
                result[key] = {
                    "price": safe_float(row.get("lastPrice")),
                    "change24": safe_float(row.get("price24hPcnt")),
                    "timestamp": row.get("ts"),
                    "bid": safe_float(row.get("bid1Price")),
                    "ask": safe_float(row.get("ask1Price")),
                    "symbol": sym,
                }
    except Exception as e:
        logging.exception("LBank request failed")
        result["errors"].append(f"LBank: {e}")

    return result

def build_message(data):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "📊 <b>اقتصاد برتر | گزارش بازار</b>",
        f"🕒 زمان تهیه گزارش: <code>{now}</code>",
        "",
        "🟡 <b>طلای جهانی</b>",
    ]

    gold = data["gold_api"]
    if gold:
        lines.append(f"• مرجع XAU/USD — Gold-API: <b>${fmt_price(gold['price'])}</b>")
        lines.append(f"  آخرین زمان اعلام‌شده منبع: <code>{gold['updated']}</code>")
    else:
        lines.append("• مرجع XAU/USD — Gold-API: دریافت نشد")

    paxg = data["paxg"]
    xaut = data["xaut"]
    if paxg and paxg["price"] is not None:
        lines.append(f"• LBank — PAXG/USDT: <b>${fmt_price(paxg['price'])}</b> | تغییر ۲۴ساعته: {pct_text((paxg['change24'] * 100) if paxg['change24'] is not None else None)}")
        if gold and gold["price"]:
            diff = paxg["price"] - gold["price"]
            diff_pct = (diff / gold["price"]) * 100
            lines.append(f"  اختلاف PAXG با مرجع XAU: <b>${fmt_price(diff)}</b> ({pct_text(diff_pct)})")
    else:
        lines.append("• LBank — PAXG/USDT: نماد در دسترس نبود یا داده دریافت نشد")

    if xaut and xaut["price"] is not None:
        lines.append(f"• LBank — XAUT/USDT: <b>${fmt_price(xaut['price'])}</b> | تغییر ۲۴ساعته: {pct_text((xaut['change24'] * 100) if xaut['change24'] is not None else None)}")
    else:
        lines.append("• LBank — XAUT/USDT: نماد در دسترس نبود یا داده دریافت نشد")

    lines.extend(["", "₿ <b>بیت‌کوین</b>"])
    btc = data["btc"]
    if btc and btc["price"] is not None:
        ch = (btc["change24"] * 100) if btc["change24"] is not None else None
        lines.append(f"• LBank — BTC/USDT: <b>${fmt_price(btc['price'], 2)}</b>")
        lines.append(f"• تغییر ۲۴ساعته: <b>{pct_text(ch)}</b>")
    else:
        lines.append("• LBank — BTC/USDT: دریافت نشد")

    # Trendo intentionally remains inactive until the user receives permission
    # and obtains official API documentation/credentials.
    lines.extend([
        "",
        "🏦 <b>Trendo:</b> اتصال غیرفعال — در انتظار مجوز و API رسمی",
    ])

    alerts = []
    for label, item in (("PAXG در LBank", paxg), ("XAUT در LBank", xaut), ("بیت‌کوین در LBank", btc)):
        if item and item.get("change24") is not None:
            ch = item["change24"] * 100
            if abs(ch) >= ALERT_THRESHOLD:
                direction = "افزایش" if ch > 0 else "کاهش"
                alerts.append(f"⚠️ {label}: {direction} {abs(ch):.2f}% در ۲۴ ساعت")
    if alerts:
        lines.extend(["", "🚨 <b>هشدار نوسان (بر اساس تغییر ۲۴ساعته)</b>"])
        lines.extend(alerts)

    if data["errors"]:
        lines.extend(["", "⚠️ برخی منابع پاسخ ندادند:"])
        lines.extend([f"• {err[:180]}" for err in data["errors"]])

    lines.extend([
        "",
        "<i>توجه: PAXG و XAUT توکن‌های با پشتوانه طلا هستند و دقیقاً همان قرارداد نقدی XAU/USD در بروکر نیستند. اختلاف‌ها می‌تواند ناشی از اسپرد، نقدشوندگی و اختلاف USDT با USD باشد. این گزارش توصیه معاملاتی نیست.</i>",
        "",
        "منابع: Gold-API.com | LBank API | Trendo (پس از اخذ مجوز)",
        "© اقتصاد برتر",
    ])
    return "\n".join(lines)

def send_telegram(text):
    if not BOT_TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN تنظیم نشده است.")
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": CHANNEL_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    r = requests.post(url, json=payload, timeout=HTTP_TIMEOUT)
    r.raise_for_status()
    response = r.json()
    if not response.get("ok"):
        raise RuntimeError(f"Telegram API error: {response}")
    return response

def main():
    if not BOT_TOKEN:
        print("خطا: ابتدا TELEGRAM_BOT_TOKEN را در Secrets تنظیم کنید.", file=sys.stderr)
        sys.exit(2)
    logging.info("Fetching prices...")
    data = get_market_data()
    message = build_message(data)
    logging.info("Sending report to %s", CHANNEL_ID)
    send_telegram(message)
    logging.info("Report sent.")

if __name__ == "__main__":
    main()
