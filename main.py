#!/usr/bin/env python3
# اقتصاد برتر | تصویر اختصاصی قیمت انس جهانی

import os
import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import requests
from PIL import Image, ImageDraw, ImageFont, features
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

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FONT_PATH = os.path.join(BASE_DIR, "Vazirmatn-Regular.ttf")


def load_persian_font(size):
    if not os.path.exists(FONT_PATH):
        raise FileNotFoundError(
            f"Persian font not found: {FONT_PATH}"
        )

    if not features.check("raqm"):
        raise RuntimeError(
            "Pillow RAQM is unavailable. "
            "Persian text rendering requires RAQM."
        )

    return ImageFont.truetype(
        FONT_PATH,
        size,
        layout_engine=ImageFont.Layout.RAQM
    )


def get_gold_api():
    response = requests.get(
        GOLD_API_URL,
        timeout=HTTP_TIMEOUT
    )
    response.raise_for_status()

    data = response.json()
    price = float(data["price"])

    updated = (
        data.get("updatedAt")
        or data.get("updated_at")
        or "زمان اعلام نشده"
    )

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
        result["errors"].append(str(error))

    return result


def create_price_image(gold):
    logging.info("Creating Persian image with Pillow RAQM.")

    price = gold["price"]

    now_utc = datetime.now(timezone.utc)
    now_iran = now_utc.astimezone(
        ZoneInfo("Asia/Tehran")
    )

    width = 2160
    height = 1260

    background = "#101827"
    panel = "#172338"
    gold_color = "#F4C45E"
    border_color = "#D5A843"
    light_text = "#C8D2E2"

    image = Image.new(
        "RGB",
        (width, height),
        background
    )

    draw = ImageDraw.Draw(image)

    # Main panel
    draw.rounded_rectangle(
        (63, 63, 2097, 1197),
        radius=45,
        fill=panel,
        outline=border_color,
        width=4
    )

    # Fonts
    brand_font = load_persian_font(78)
    label_font = load_persian_font(43)
    time_font = load_persian_font(33)

    english_font = ImageFont.truetype(
        FONT_PATH, 28
    )

    price_font = ImageFont.truetype(
        FONT_PATH, 98
    )

    small_font = ImageFont.truetype(
        FONT_PATH, 25
    )

    # Brand - Persian RTL
    draw.text(
        (1080, 190),
        "اقتصاد برتر",
        font=brand_font,
        fill=gold_color,
        anchor="mm",
        direction="rtl",
        language="fa"
    )

    # English title
    draw.text(
        (1080, 297),
        "GLOBAL GOLD MARKET",
        font=english_font,
        fill=light_text,
        anchor="mm"
    )

    # Separator
    draw.line(
        (216, 351, 1944, 351),
        fill=border_color,
        width=3
    )

    # Instrument
    draw.text(
        (1080, 459),
        "XAU / USD",
        font=load_persian_font(64),
        fill="white",
        anchor="mm"
    )

    # Persian description
    draw.text(
        (1080, 603),
        "قیمت هر اونس طلا",
        font=label_font,
        fill=light_text,
        anchor="mm",
        direction="rtl",
        language="fa"
    )

    # Live price
    draw.text(
        (1080, 783),
        f"${price:,.2f}",
        font=price_font,
        fill=gold_color,
        anchor="mm"
    )

    # Separator
    draw.line(
        (360, 873, 1800, 873),
        fill="#34445C",
        width=2
    )

    # Iran update time - Persian RTL
    time_text = (
        "زمان تهیه: "
        + now_iran.strftime("%Y/%m/%d  %H:%M")
    )

    draw.text(
        (1080, 963),
        time_text,
        font=time_font,
        fill="#E5EAF2",
        anchor="mm",
        direction="rtl",
        language="fa"
    )

    # Data source
    draw.text(
        (1080, 1058),
        "Data: Gold-API.com",
        font=small_font,
        fill="#AAB6C8",
        anchor="mm"
    )

    # Brand footer
    draw.text(
        (1080, 1143),
        "© EGHTESAD BARTAR",
        font=small_font,
        fill=gold_color,
        anchor="mm"
    )

    output_path = os.path.join(
        BASE_DIR,
        IMAGE_FILE
    )

    image.save(
        output_path,
        format="PNG"
    )

    logging.info("Persian image created successfully.")

    return output_path


def send_photo(image_path, caption):
    if not BOT_TOKEN:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN تنظیم نشده است."
        )

    url = (
        f"https://api.telegram.org/"
        f"bot{BOT_TOKEN}/sendPhoto"
    )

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
        raise RuntimeError(
            f"Telegram error: {error}"
        )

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
