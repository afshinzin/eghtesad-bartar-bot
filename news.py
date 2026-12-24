
import os
import re
import json
import html
import logging
import hashlib
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import requests

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
CHANNEL_ID = os.getenv("CHANNEL_ID", "@ZINALDINI5016").strip()
SEEN_FILE = "news_seen.json"
MAX_NEWS = 5
TIMEOUT = 20

FEEDS = [
    ("BBC فارسی", "https://feeds.bbci.co.uk/persian/rss.xml"),
    ("ایسنا", "https://www.isna.ir/rss"),
    ("خبرگزاری مهر", "https://www.mehrnews.com/rss"),
    ("ایرنا", "https://www.irna.ir/rss"),
    ("تابناک", "https://www.tabnak.ir/fa/rss/allnews"),
    ("خبرگزاری تسنیم", "https://www.tasnimnews.com/fa/rss/feed/0/8/0/مهمترین-اخبار-تسنیم"),
]

KEYWORDS = [
    "اقتصاد", "اقتصادی", "تورم", "نرخ بهره", "بانک مرکزی",
    "دلار", "ارز", "طلا", "سکه", "بورس", "نفت", "انرژی",
    "بیت کوین", "بیت‌کوین", "رمزارز", "کریپتو", "تحریم",
    "صادرات", "واردات", "تجارت", "بودجه", "فدرال رزرو",
    "فدرال", "جنگ", "مذاکرات", "تحریم", "تعرفه", "نرخ ارز",
    "اونس", "بازار جهانی", "سرمایه گذاری", "سرمایه‌گذاری",
]

def clean_text(value):
    value = re.sub(r"<[^>]+>", " ", value or "")
    value = html.unescape(value)
    return re.sub(r"\s+", " ", value).strip()

def get_child_text(element, names):
    for child in list(element):
        tag = child.tag.split("}")[-1].lower()
        if tag in names:
            return "".join(child.itertext()).strip()
    return ""

def parse_feed(xml_text):
    root = ET.fromstring(xml_text)
    items = []

    for element in root.iter():
        tag = element.tag.split("}")[-1].lower()
        if tag not in ("item", "entry"):
            continue

        title = get_child_text(element, {"title"})
        link = get_child_text(element, {"link"})
        if not link:
            for child in list(element):
                if child.tag.split("}")[-1].lower() == "link":
                    link = child.attrib.get("href", "")
                    break

        summary = get_child_text(
            element, {"description", "summary", "encoded", "content"}
        )
        published = get_child_text(
            element, {"pubdate", "published", "updated", "date"}
        )

        if title and link:
            items.append({
                "title": clean_text(title),
                "summary": clean_text(summary)[:500],
                "link": link.strip(),
                "published": published,
            })

    return items

def is_relevant(item):
    text = (item["title"] + " " + item["summary"]).lower()
    return any(word.lower() in text for word in KEYWORDS)

def get_news_age_hours(published):
    if not published:
        return None
    try:
        dt = parsedate_to_datetime(published)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - dt.astimezone(timezone.utc)).total_seconds() / 3600
    except Exception:
        return None

def analyze_impact(text):
    t = text.lower()
    gold = "نامشخص"
    dollar = "نامشخص"
    bitcoin = "نامشخص"
    reasons = []

    if any(w in t for w in ["جنگ", "حمله", "تنش نظامی", "ناامنی", "بحران سیاسی"]):
        gold = "احتمال افزایش تقاضای دارایی امن"
        reasons.append("افزایش ریسک سیاسی می‌تواند تقاضای طلا را تقویت کند.")
    if any(w in t for w in ["نرخ بهره", "فدرال رزرو", "بانک مرکزی آمریکا"]):
        gold = "وابسته به جهت سیاست پولی و ارزش دلار"
        bitcoin = "احتمال افزایش نوسان"
        reasons.append("تغییر انتظارات نرخ بهره می‌تواند بر دلار، طلا و دارایی‌های پرریسک اثر بگذارد.")
    if any(w in t for w in ["تورم", "شاخص قیمت مصرف کننده", "شاخص قیمت مصرف‌کننده"]):
        gold = "وابسته به واکنش نرخ بهره و دلار"
        reasons.append("آمار تورم می‌تواند انتظارات سیاست پولی را تغییر دهد.")
    if any(w in t for w in ["تحریم", "مذاکرات", "توافق هسته ای", "توافق هسته‌ای"]):
        dollar = "احتمال اثرگذاری بر انتظارات بازار ارز ایران"
        reasons.append("تحولات تحریم و مذاکرات می‌تواند بر انتظارات ارزی اثر بگذارد.")
    if any(w in t for w in ["نفت", "اوپک", "عرضه نفت"]):
        reasons.append("خبرهای نفتی ممکن است بر انتظارات تورمی و بازار ارز اثر غیرمستقیم داشته باشند.")
    if any(w in t for w in ["بیت کوین", "بیت‌کوین", "رمزارز", "کریپتو"]):
        bitcoin = "اثر مستقیم بر احساسات بازار رمزارزها؛ جهت نیازمند بررسی جزئیات خبر"

    if not reasons:
        reasons.append("اثر بازار به جزئیات خبر و واکنش معامله‌گران بستگی دارد.")

    return gold, dollar, bitcoin, reasons[:2]

def load_seen():
    try:
        with open(SEEN_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return set(data if isinstance(data, list) else [])
    except (FileNotFoundError, json.JSONDecodeError):
        return set()

def save_seen(seen):
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(seen)[-1000:], f, ensure_ascii=False, indent=2)

def item_id(item):
    raw = item["link"] or item["title"]
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()

def send_telegram(message):
    if not BOT_TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN تنظیم نشده است.")

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    response = requests.post(
        url,
        json={
            "chat_id": CHANNEL_ID,
            "text": message,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        },
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    result = response.json()
    if not result.get("ok"):
        raise RuntimeError(f"Telegram error: {result}")
    return result

def main():
    seen = load_seen()
    collected = []
    feed_errors = []

    for source, feed_url in FEEDS:
        try:
            response = requests.get(
                feed_url,
                timeout=TIMEOUT,
                headers={"User-Agent": "EghtesadBartarBot/1.0"},
            )
            response.raise_for_status()

            for item in parse_feed(response.text):
                item["source"] = source
                item["id"] = item_id(item)

                if item["id"] in seen or not is_relevant(item):
                    continue

                age = get_news_age_hours(item["published"])
                if age is not None and (age < 0 or age > 12):
                    continue

                collected.append(item)

        except Exception as exc:
            logging.warning("Feed failed (%s): %s", source, exc)
            feed_errors.append(source)

    # حذف تکرارهای احتمالی بین منابع با عنوان یکسان
    unique = {}
    for item in collected:
        key = re.sub(r"\W+", "", item["title"].lower())
        if key and key not in unique:
            unique[key] = item

    news = list(unique.values())[:MAX_NEWS]

    if not news:
        logging.info("No new relevant news.")
        save_seen(seen)
        return

    iran_now = datetime.now(ZoneInfo("Asia/Tehran"))
    lines = [
        "📰 <b>اقتصاد برتر | گزیده اخبار بازار</b>",
        f"🕒 زمان انتشار: <code>{iran_now:%Y/%m/%d - %H:%M}</code> به وقت ایران",
        "",
    ]

    for index, item in enumerate(news, 1):
        title = html.escape(item["title"])
        source = html.escape(item["source"])
        link = html.escape(item["link"], quote=True)
        text = item["title"] + " " + item["summary"]
        gold, dollar, bitcoin, reasons = analyze_impact(text)

        lines.extend([
            f"<b>{index}. {title}</b>",
            f"منبع: {source}",
            f"<a href=\"{link}\">مشاهده خبر</a>",
            f"🟡 اثر احتمالی بر طلا: {html.escape(gold)}",
            f"💵 اثر احتمالی بر دلار: {html.escape(dollar)}",
            f"₿ اثر احتمالی بر بیت‌کوین: {html.escape(bitcoin)}",
            f"تحلیل: {html.escape(' '.join(reasons))}",
            "",
        ])

    lines.extend([
        "📌 این دسته‌بندی، تحلیل خودکار بر اساس کلیدواژه‌هاست و توصیه معاملاتی نیست.",
        "© اقتصاد برتر",
    ])

    send_telegram("\n".join(lines))

    for item in news:
        seen.add(item["id"])
    save_seen(seen)
    logging.info("Published %s news items.", len(news))

if __name__ == "__main__":
    main()
