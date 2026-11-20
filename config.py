import aiosqlite
from aiogram.types import KeyboardButton
from aiogram.utils.keyboard import ReplyKeyboardBuilder

# ==========================================
# ⚙️ CONFIGURATION (EDIT THESE)
# ==========================================
TOKEN = "9076483435:AAH5vUaLsMBT4Qej4Cjy0nVJVSJt2whtipE"
ADMIN_ID = 5402377989  # Your numeric Telegram ID
ADMIN_USERNAME = "Withered_Sina"  # Without the @
CARD_NUMBER = "۶۰۳۷-۹۹۹۹-۹۹۹۹-۹۹۹۹"
CARD_HOLDER = "سینا ..."
DB_PATH = "data/shop.db"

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
    cart_text = f"🛒 سبد خرید من ({count})" if count > 0 else "🛒 سبد خرید من"

    builder = ReplyKeyboardBuilder()
    builder.button(text="🛍 دسته‌بندی محصولات")
    builder.button(text=cart_text)
    builder.button(text="👨‍💻 تست پنل مدیریت (ویژه صاحبان پیج)")
    builder.button(text="📞 پشتیبانی و راهنما")
    builder.adjust(2, 1, 1)
    return builder.as_markup(resize_keyboard=True)

def cancel_keyboard():
    builder = ReplyKeyboardBuilder()
    builder.button(text="🔙 انصراف و بازگشت")
    return builder.as_markup(resize_keyboard=True)

def phone_request_keyboard():
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text="📱 ارسال خودکار شماره تلگرام من", request_contact=True))
    builder.add(KeyboardButton(text="🔙 انصراف و بازگشت"))
    builder.adjust(1)
    return builder.as_markup(resize_keyboard=True)

def admin_main_keyboard():
    builder = ReplyKeyboardBuilder()
    builder.button(text="📁 مدیریت دسته‌بندی‌ها")
    builder.button(text="📦 مدیریت محصولات")
    builder.button(text="🏠 خروج از پنل مدیریت")
    builder.adjust(2, 1)
    return builder.as_markup(resize_keyboard=True)
