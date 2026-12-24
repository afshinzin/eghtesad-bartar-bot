import os
import html
import logging
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo

import requests

from main import get_market_data
from news import FEEDS, parse_feed, analyze_impact

logging.basicConfig(level=logging.INFO)

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
CHANNEL = os.getenv("CHANNEL_ID", "@ZINALDINI5016").strip()
TIMEOUT = 20


def fmt_price(value):
    return f"{float(value):,.2f}"


def get_recent_news():
    results = []
    cutoff = datetime.now(timezone.utc) - timedelta(days=7)

    for source, url in FEEDS:
        try:
            response = requests.get(
                url,
                timeout=TIMEOUT,
                headers={"User-Agent": "EghtesadBartarBot/1.0"}
            )
            response.raise_for_status()

            for item in parse_feed(response.text):
                try:
                    dt = parsedate_to_datetime(item.get("published", ""))
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=timezone.utc)

                    if dt.astimezone(timezone.utc) < cutoff:
                        continue
                except Exception:
                    continue

                item["source"] = source
                results.append(item)

        except Exception as exc:
            logging.warning("News source failed: %s - %s", source, exc)

    unique = {}
    for item in results:
        title = item.get("title", "").strip().lower()
        if title and title not in unique:
            unique[title] = item

    return list(unique.values())[:12]


def send_telegram(message):
    if not TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN تنظیم نشده است.")

    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"

    response = requests.post(
        url,
        json={
            "chat_id": CHANNEL,
            "text": message,
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        },
        timeout=TIMEOUT
    )

    response.raise_for_status()

    if not response.json().get("ok"):
        raise RuntimeError("ارسال گزارش به تلگرام ناموفق بود.")


def main():
    now = datetime.now(ZoneInfo("Asia/Tehran"))

    data = get_market_data()
    gold = data.get("gold_api")

    lines = [
        "📊 <b>اقتصاد برتر | گزارش هفتگی بازار</b>",
        f"📅 جمعه {now:%Y/%m/%d}",
        "",
        "🟡 <b>وضعیت طلای جهانی</b>"
    ]

    if gold:
        lines.append(
            f"قیمت فعلی هر اونس XAU/USD: "
            f"<b>${fmt_price(gold['price'])}</b>"
        )
        lines.append("منبع قیمت: Gold-API.com")
    else:
        lines.append("قیمت انس جهانی دریافت نشد.")

    lines.extend([
        "",
        "📰 <b>مهم‌ترین خبرهای هفت روز گذشته</b>"
    ])

    news = get_recent_news()
    added = 0

    for item in news:
        title = html.escape(item.get("title", ""))
        source = html.escape(item.get("source", ""))
        link = html.escape(item.get("link", ""), quote=True)

        gold_effect, dollar_effect, btc_effect, reasons = analyze_impact(
            item.get("title", "") + " " + item.get("summary", "")
        )

        block = [
            f"{added + 1}. <b>{title}</b>",
            f"منبع: {source}",
            f'<a href="{link}">مشاهده خبر</a>',
            (
                "اثر احتمالی: "
                f"طلا: {html.escape(gold_effect)}؛ "
                f"دلار: {html.escape(dollar_effect)}؛ "
                f"بیت‌کوین: {html.escape(btc_effect)}"
            ),
            ""
        ]

        if len("\n".join(lines + block)) > 3700:
            break

        lines.extend(block)
        added += 1

        if added >= 8:
            break

    if added == 0:
        lines.append("خبر قابل بررسی از منابع RSS دریافت نشد.")

    lines.extend([
        "",
        "📌 <b>جمع‌بندی هفتگی</b>",
        "بازار طلا در هفته آینده به داده‌های تورمی، "
        "سیاست بانک‌های مرکزی و تحولات سیاسی حساس خواهد بود.",
        "",
        "توجه: این گزارش قیمت لحظه‌ای را نشان می‌دهد، "
        "نه بازده محاسبه‌شده هفتگی.",
        "این گزارش توصیه معاملاتی نیست.",
        "",
        "منبع قیمت: Gold-API.com",
        "منابع خبر: خوراک‌های RSS",
        "© اقتصاد برتر"
    ])

    send_telegram("\n".join(lines))
    logging.info("Weekly report published.")


if __name__ == "__main__":
    main()
