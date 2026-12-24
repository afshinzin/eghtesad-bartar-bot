#!/usr/bin/env python3
# اقتصاد برتر | تصویر اختصاصی قیمت انس جهانی

import os
import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import requests
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches

from matplotlib.font_manager import FontProperties

import arabic_reshaper
from bidi.algorithm import get_display

from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
CHANNEL_ID = os.getenv("CHANNEL_ID", "@ZINALDINI5016").strip()

GOLD_API_URL = "https://api.gold-api.com/price/XAU"
HTTP_TIMEOUT = 25
IMAGE_FILE = "gold_report.png"

# بارگذاری مستقیم فونت فارسی وزیرمتن
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FONT_PATH = os.path.join(BASE_DIR, "Vazirmatn-Regular.ttf")

if not os.path.exists(FONT_PATH):
    raise FileNotFoundError(
        f"Persian font not found: {FONT_PATH}"
    )

PERSIAN_FONT = FontProperties(fname=FONT_PATH)


def fa(text):
    """اتصال حروف فارسی و تنظیم جهت راست به چپ"""
    reshaped_text = arabic_reshaper.reshape(str(text))
    return get_display(reshaped_text)


def fmt_price(value, digits=2):
    if value is None:
        return "دریافت نشد"
    return f"{value:,.{digits}f}"


def pct_text(value):
    if value is None:
        return "ناموجود"
    sign = "+" if value > 0 else ""
    return f"{sign}{value:.2f}%"


def get_gold_api():
    response = requests.get(
        GOLD_API_URL,
        timeout=HTTP_TIMEOUT
    )
    response.raise_for_status()

    data = response.json()
    price = float(data["price"])
    updated = data.get("updatedAt") or data.get("updated_at")

    if not updated:
        updated = "زمان اعلام نشده"

    return {
        "price": price,
        "updated": str(updated),
        "source": "Gold-API.com"
    }


def get_market_data():
    result = {
        "gold_api": None,
        "paxg": None,
        "xaut": None,
        "btc": None,
        "errors": []
    }

    try:
        result["gold_api"] = get_gold_api()
    except Exception as error:
        logging.exception("Gold API request failed")
        result["errors"].append(f"Gold-API: {error}")

    return result


def create_price_image(gold):
    price = gold["price"]

    now_utc = datetime.now(timezone.utc)
    now_iran = now_utc.astimezone(
        ZoneInfo("Asia/Tehran")
    )

    fig = plt.figure(figsize=(12, 7), dpi=180)
    fig.patch.set_facecolor("#101827")

    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 7)
    ax.axis("off")
    ax.set_facecolor("#101827")

    # Background panels
    ax.add_patch(
        patches.FancyBboxPatch(
            (0.35, 0.35), 11.3, 6.3,
            boxstyle="round,pad=0.03,rounding_size=0.25",
            facecolor="#172338",
            edgecolor="#D5A843",
            linewidth=2
        )
    )

    # Brand
    ax.text(
        6, 5.95, fa("اقتصاد برتر"),
        color="#F4C45E",
        fontsize=31,
        ha="center",
        fontproperties=PERSIAN_FONT,
        fontweight="bold"
    )

    ax.text(
        6, 5.35, "GLOBAL GOLD MARKET",
        color="#C8D2E2",
        fontsize=13,
        ha="center",
        fontweight="bold"
    )

    ax.plot(
        [1.2, 10.8], [5.05, 5.05],
        color="#D5A843",
        linewidth=1.5
    )

    # Instrument
    ax.text(
        6, 4.45, "XAU / USD",
        color="white",
        fontsize=24,
        ha="center",
        fontweight="bold"
    )

    ax.text(
        6, 3.65, fa("قیمت هر اونس طلا"),
        color="#C8D2E2",
        fontsize=17,
        ha="center",
        fontproperties=PERSIAN_FONT
    )

    # Live price
    ax.text(
        6, 2.65, f"${price:,.2f}",
        color="#F4C45E",
        fontsize=39,
        ha="center",
        fontweight="bold"
    )

    ax.plot(
        [2.0, 10.0], [2.15, 2.15],
        color="#34445C",
        linewidth=1
    )

    # Update time
    ax.text(
        6, 1.65,
        fa("زمان تهیه: ") + now_iran.strftime(
            "%Y/%m/%d  %H:%M"
        ),
        color="#E5EAF2",
        fontsize=13,
        ha="center",
        fontproperties=PERSIAN_FONT
    )

    ax.text(
        6, 1.12,
        "Data: Gold-API.com",
        color="#AAB6C8",
        fontsize=10,
        ha="center"
    )

    ax.text(
        6, 0.65,
        "© EGHTESAD BARTAR",
        color="#F4C45E",
        fontsize=11,
        ha="center",
        fontweight="bold"
    )

    output_path = os.path.join(BASE_DIR, IMAGE_FILE)

    fig.savefig(
        output_path,
        dpi=180,
        facecolor=fig.get_facecolor(),
        bbox_inches="tight",
        pad_inches=0.05
    )

    plt.close(fig)

    return output_path


def send_telegram(message):
    if not BOT_TOKEN:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN تنظیم نشده است."
        )

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    response = requests.post(
        url,
        json={
            "chat_id": CHANNEL_ID,
            "text": message,
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        },
        timeout=HTTP_TIMEOUT
    )

    response.raise_for_status()

    result = response.json()

    if not result.get("ok"):
        raise RuntimeError(f"Telegram error: {result}")

    return result


def send_photo(image_path, caption):
    if not BOT_TOKEN:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN تنظیم نشده است."
        )

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto"

    with open(image_path, "rb") as photo:
        response = requests.post(
            url,
            data={
                "chat_id": CHANNEL_ID,
                "caption": caption,
                "parse_mode": "HTML"
            },
            files={"photo": photo},
            timeout=HTTP_TIMEOUT
        )

    try:
        result = response.json()
    except ValueError:
        result = {}

    if response.status_code != 200 or not result.get("ok"):
        error = result.get(
            "description",
            response.text[:1000]
        )
        logging.error(
            "Telegram sendPhoto failed: %s",
            error
        )
        raise RuntimeError(f"Telegram error: {error}")

    sent = result.get("result", {})
    chat = sent.get("chat", {})

    print(
        "TELEGRAM_RESPONSE:",
        response.status_code,
        flush=True
    )
    print(
        "TELEGRAM_MESSAGE_ID:",
        sent.get("message_id"),
        flush=True
    )
    print(
        "TELEGRAM_CHAT_ID:",
        chat.get("id"),
        flush=True
    )
    print(
        "TELEGRAM_CHAT_TITLE:",
        chat.get("title"),
        flush=True
    )
    print(
        "TELEGRAM_CHAT_USERNAME:",
        chat.get("username"),
        flush=True
    )

    logging.info("Telegram photo sent successfully.")

    return result


def main():
    logging.info(
        "Starting Eghtesad Bartar market report."
    )

    if not BOT_TOKEN:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN تنظیم نشده است."
        )

    if not CHANNEL_ID:
        raise RuntimeError(
            "CHANNEL_ID تنظیم نشده است."
        )

    market = get_market_data()
    gold = market.get("gold_api")

    if not gold:
        raise RuntimeError(
            "دریافت قیمت طلا از Gold-API ناموفق بود."
        )

    logging.info(
        "Gold price received: %s",
        gold["price"]
    )

    image_path = create_price_image(gold)

    logging.info(
        "Price image created: %s",
        image_path
    )

    caption = (
        "<b>اقتصاد برتر | گزارش بازار جهانی طلا</b>\n\n"
        f"قیمت هر اونس طلا: "
        f"<b>${gold['price']:,.2f}</b>\n"
        f"آخرین زمان اعلام منبع: {gold['updated']}\n"
        "منبع قیمت: Gold-API.com\n"
        "نماد: XAU/USD"
    )

    send_photo(image_path, caption)

    logging.info(
        "Market report completed successfully."
    )


if __name__ == "__main__":
    main()
