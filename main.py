
#!/usr/bin/env python3
# اقتصاد برتر | تصویر اختصاصی قیمت انس جهانی

import os
import sys
import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import requests
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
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


def fa(text):
    """Shape Persian text for image rendering."""
    return get_display(arabic_reshaper.reshape(str(text)))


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
    response = requests.get(GOLD_API_URL, timeout=HTTP_TIMEOUT)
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
    """
    فقط قیمت انس جهانی دریافت می‌شود.
    کلیدهای قدیمی با مقدار None حفظ شده‌اند تا
    بخش‌هایی از فایل هفتگی که هنوز از آن‌ها استفاده می‌کنند
    با خطای KeyError مواجه نشوند.
    """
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
    now_iran = now_utc.astimezone(ZoneInfo("Asia/Tehran"))

    plt.rcParams["font.family"] = "DejaVu Sans"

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
        fontweight="bold"
    )

    ax.text(
        6, 5.35, "GLOBAL GOLD MARKET",
        color="#C8D2E2",
        fontsize=13,
        ha="center",
        fontweight="bold"
    )

    ax.plot([1.2, 10.8], [5.05, 5.05],
            color="#D5A843", linewidth=1.5)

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
        ha="center"
    )

    # Live price
    ax.text(
        6, 2.65, f"${price:,.2f}",
        color="#F4C45E",
        fontsize=39,
        ha="center",
        fontweight="bold"
    )

    ax.plot([2.0, 10.0], [2.15, 2.15],
            color="#34445C", linewidth=1)

    # Update time
    ax.text(
        6, 1.65,
        fa("زمان تهیه: ") + now_iran.strftime("%Y/%m/%d  %H:%M"),
        color="#E5EAF2",
        fontsize=13,
        ha="center"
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

    fig.savefig(
        IMAGE_FILE,
        dpi=180,
        facecolor=fig.get_facecolor(),
        bbox_inches="tight",
        pad_inches=0.05
    )
    plt.close(fig)

    return IMAGE_FILE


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
        raise RuntimeError("TELEGRAM_BOT_TOKEN تنظیم نشده است.")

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

    response.raise_for_status()
    result = response.json()

    if not result.get("ok"):
        raise RuntimeError(f"Telegram photo error: {result}")

    return result


def build_message(data):
    gold = data.get("gold_api")

    if not gold:
        return (
            "⚠️ <b>اقتصاد برتر</b>\n"
            "دریافت قیمت انس جهانی ناموفق بود.\n"
            "لطفاً در اجرای بعدی دوباره تلاش می‌کنیم."
        )

    now_iran = datetime.now(timezone.utc).astimezone(
        ZoneInfo("Asia/Tehran")
    )

    return (
        "🟡 <b>اقتصاد برتر | قیمت جهانی طلا</b>\n\n"
        f"💰 قیمت هر اونس: <b>${fmt_price(gold['price'])}</b>\n"
        "📌 نماد: <b>XAU/USD</b>\n"
        f"🕒 زمان گزارش: <code>{now_iran:%Y/%m/%d %H:%M}</code>\n\n"
        "منبع داده: Gold-API.com\n"
        "© اقتصاد برتر\n"
        "<i>این گزارش توصیه معاملاتی نیست.</i>"
    )


def main():
    if not BOT_TOKEN:
        print(
            "خطا: TELEGRAM_BOT_TOKEN در GitHub Secrets تنظیم نشده است.",
            file=sys.stderr
        )
        sys.exit(2)

    logging.info("Getting XAU/USD price...")
    data = get_market_data()

    message = build_message(data)

    if not data["gold_api"]:
        send_telegram(message)
        raise RuntimeError("قیمت طلا دریافت نشد؛ تصویر ارسال نشد.")

    image_path = create_price_image(data["gold_api"])

    logging.info("Sending branded gold image...")
    send_photo(image_path, message)

    logging.info("Report sent successfully.")


if __name__ == "__main__":
    main()
