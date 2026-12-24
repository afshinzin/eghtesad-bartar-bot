
import os
import html
import logging
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo

from main import get_market_data, fmt_price, pct_text
from news import FEEDS, parse_feed, clean_text, analyze_impact
import requests

logging.basicConfig(level=logging.INFO)

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
CHANNEL = os.getenv("CHANNEL_ID", "@ZINALDINI5016").strip()
TIMEOUT = 20

def get_recent_news():
    results = []
    cutoff = datetime.now(timezone.utc) - timedelta(days=7)

    for source, url in FEEDS:
        try:
            r = requests.get(
                url,
                timeout=TIMEOUT,
                headers={"User-Agent": "EghtesadBartarBot/1.0"}
            )
            r.raise_for_status()

            for item in parse_feed(r.text):
                published = item.get("published", "")
                try:
                    dt = parsedate_to_datetime(published)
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
        title = item["title"].strip().lower()
        if title and title not in unique:
            unique[title] = item

    return list(unique.values())[:12]

def send_telegram(message):
    if not TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN تنظیم نشده است.")

    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    r = requests.post(
        url,
        json={
            "chat_id": CHANNEL,
            "text": message,
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        },
        timeout=TIMEOUT
    )
    r.raise_for_status()
    if not r.json().get("ok"):
        raise RuntimeError("ارسال گزارش به تلگرام ناموفق بود.")

def main():
    now = datetime.now(ZoneInfo("Asia/Tehran"))
    data = get_market_data()

    lines = [
        "📊 <b>اقتصاد برتر | گزارش هفتگی بازارها</b>",
        f"📅 جمعه {now:%Y/%m/%d}",
        "",
        "🟡 <b>وضعیت بازار طلا</b>"
    ]

    gold = data.get("gold_api")
    if gold:
        lines.append(f"قیمت مرجع انس جهانی: <b>${fmt_price(gold['price'])}</b>")
        lines.append(f"منبع: {html.escape(gold['source'])}")
    else:
        lines.append("قیمت انس جهانی دریافت نشد.")

    lines.extend(["", "₿ <b>وضعیت بیت‌کوین</b>"])
    btc = data.get("btc")
    if btc and btc.get("price") is not None:
        change = btc.get("change24")
        change = change * 100 if change is not None else None
        lines.append(f"قیمت BTC/USDT: <b>${fmt_price(btc['price'])}</b>")
        lines.append(f"تغییر ۲۴ ساعته: <b>{pct_text(change)}</b>")
    else:
        lines.append("قیمت بیت‌کوین دریافت نشد.")

    lines.extend(["", "📰 <b>مهم‌ترین خبرهای هفته</b>"])
    news = get_recent_news()

    if news:
        for i, item in enumerate(news[:8], 1):
            title = html.escape(item["title"])
            source = html.escape(item["source"])
            link = html.escape(item["link"], quote=True)
            gold_effect, dollar_effect, btc_effect, reasons = analyze_impact(
                item["title"] + " " + item["summary"]
            )
            lines.extend([
                f"{i}. <b>{title}</b>",
                f"منبع: {source}",
                f"<a href=\"{link}\">مشاهده خبر</a>",
                f"اثر احتمالی: طلا: {html.escape(gold_effect)}؛ دلار: {html.escape(dollar_effect)}؛ بیت‌کوین: {html.escape(btc_effect)}",
                ""
            ])
    else:
        lines.append("خبر قابل بررسی از منابع RSS دریافت نشد.")

    lines.extend([
        "📌 <b>جمع‌بندی هفتگی</b>",
        "بازارها در هفته آینده به داده‌های تورمی، سیاست بانک‌های مرکزی، تحولات سیاسی و جریان نقدینگی حساس خواهند بود.",
        "این جمع‌بندی جایگزین بررسی داده‌های واقعی و تحلیل تخصصی نیست.",
        "",
        "منابع قیمت: Gold-API و LBank",
        "منابع خبر: خوراک‌های RSS فهرست‌شده در ربات",
        "© اقتصاد برتر"
    ])

    send_telegram("\n".join(lines))
    logging.info("Weekly report published.")

if __name__ == "__main__":
    main()
