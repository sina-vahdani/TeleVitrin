import os
import aiosqlite
from dotenv import load_dotenv
from aiogram.types import KeyboardButton
from aiogram.utils.keyboard import ReplyKeyboardBuilder

load_dotenv()

# ==========================================
# ⚙️ CONFIGURATION (EDIT THESE OR USE .env)
# ==========================================
TOKEN = os.getenv("BOT_TOKEN", "9076483435:AAH5vUaLsMBT4Qej4Cjy0nVJVSJt2whtipE")
ADMIN_ID = int(os.getenv("ADMIN_ID", "5402377989"))  # Your numeric Telegram ID
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "Withered_Sina")  # Without the @
CARD_NUMBER = os.getenv("CARD_NUMBER", "۶۰۳۷-۹۹۹۹-۹۹۹۹-۹۹۹۹")
CARD_HOLDER = os.getenv("CARD_HOLDER", "سینا ...")
DB_PATH = os.getenv("DB_PATH", "data/shop.db")


# ==========================================
# 🛠 HELPER UTILITIES
# ==========================================
def to_english_digits(text: str) -> str:
    """Converts Persian and Arabic numbers to standard English digits."""
    if not text:
        return ""
    persian_arabic = "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩"
    english = "01234567890123456789"
    return text.strip().translate(str.maketrans(persian_arabic, english))


def progress_bar(step: int, total: int = 5) -> str:
    """Renders a clean visual step indicator for multi-step flows."""
    return "🟩" * step + "⬜" * (total - step) + f"  ({step} از {total})"


async def get_cart_count(user_id: int) -> int:
    """Returns total quantity of items in the user's cart."""
    try:
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT SUM(quantity) FROM cart WHERE user_id = ?", (user_id,)) as cursor:
                row = await cursor.fetchone()
                return row[0] if row and row[0] else 0
    except Exception:
        return 0


# ==========================================
# ⌨️ DYNAMIC & SHARED KEYBOARDS
# ==========================================
async def main_menu_keyboard(user_id: int):
    count = await get_cart_count(user_id)
    cart_text = f"🛒 سبد خرید ({count})" if count > 0 else "🛒 سبد خرید"

    builder = ReplyKeyboardBuilder()
    builder.button(text="🛍 مشاهده محصولات")
    builder.button(text=cart_text)
    builder.button(text="👨‍💻 پنل مدیریت (دمو)")
    builder.button(text="📞 پشتیبانی")
    builder.adjust(2, 1, 1)
    return builder.as_markup(
        resize_keyboard=True,
        input_field_placeholder="از منوی زیر انتخاب کنید..."
    )


def cancel_keyboard():
    builder = ReplyKeyboardBuilder()
    builder.button(text="🔙 انصراف و بازگشت")
    return builder.as_markup(
        resize_keyboard=True,
        input_field_placeholder="پاسخ را تایپ کنید یا انصراف بزنید..."
    )


def phone_request_keyboard():
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text="📱 ارسال خودکار شماره تلگرام من", request_contact=True))
    builder.add(KeyboardButton(text="🔙 انصراف و بازگشت"))
    builder.adjust(1)
    return builder.as_markup(
        resize_keyboard=True,
        input_field_placeholder="شماره موبایل را وارد یا ارسال کنید..."
    )


def admin_main_keyboard():
    builder = ReplyKeyboardBuilder()
    builder.button(text="📁 دسته‌بندی‌ها")
    builder.button(text="📦 محصولات")
    builder.button(text="🧪 تیکت سفارش آزمایشی")
    builder.button(text="🏠 خروج به نمای مشتری")
    builder.adjust(2, 1, 1)
    return builder.as_markup(
        resize_keyboard=True,
        input_field_placeholder="بخش مدیریت را انتخاب کنید..."
    )