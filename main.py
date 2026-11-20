# main.py
import asyncio
import json
import os
import html
import aiosqlite
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, InputMediaPhoto
from aiogram.filters import CommandStart, StateFilter
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties

from config import (
    TOKEN, ADMIN_ID, ADMIN_USERNAME, CARD_NUMBER, CARD_HOLDER, DB_PATH,
    to_english_digits, get_cart_count, main_menu_keyboard, cancel_keyboard, phone_request_keyboard
)
from admin import admin_router

bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()
dp.include_router(admin_router)

# ==========================================
# 🧠 CUSTOMER FSM STATES
# ==========================================
class OrderState(StatesGroup):
    waiting_for_receipt = State()
    waiting_for_name = State()
    waiting_for_phone = State()
    waiting_for_address = State()
    waiting_for_postal_code = State()

# ==========================================
# 🗄️ DATABASE SETUP (With 1-Tap Options & Cart Qty)
# ==========================================
async def init_db():
    if not os.path.exists("data"):
        os.makedirs("data")
    try:
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("""
                             CREATE TABLE IF NOT EXISTS categories (
                                                                       id INTEGER PRIMARY KEY AUTOINCREMENT,
                                                                       name TEXT
                             )
                             """)
            await db.execute("""
                             CREATE TABLE IF NOT EXISTS products (
                                                                     id INTEGER PRIMARY KEY AUTOINCREMENT,
                                                                     category_id INTEGER,
                                                                     name TEXT,
                                                                     features TEXT,
                                                                     options TEXT DEFAULT 'تک سایز',
                                                                     price INTEGER,
                                                                     photos TEXT DEFAULT '[]',
                                                                     FOREIGN KEY(category_id) REFERENCES categories(id)
                                 )
                             """)
            await db.execute("""
                             CREATE TABLE IF NOT EXISTS cart (
                                                                 id INTEGER PRIMARY KEY AUTOINCREMENT,
                                                                 user_id INTEGER,
                                                                 product_id INTEGER,
                                                                 options TEXT,
                                                                 quantity INTEGER DEFAULT 1
                             )
                             """)

            # Seed Demo Data if empty
            cursor = await db.execute("SELECT COUNT(*) FROM categories")
            count = await cursor.fetchone()
            if count[0] == 0:
                # 1. ADD 4 CATEGORIES
                await db.executemany(
                    "INSERT INTO categories (name) VALUES (?)",
                    [
                        ("👔 پوشاک مردانه",),
                        ("👟 کفش و کتانی",),
                        ("⌚️ اکسسوری و عینک",),
                        ("🎧 لوازم جانبی دیجیتال",)
                    ]
                )

                # 2. PREPARE HIGH-QUALITY DEMO PHOTOS (Unsplash URLs)
                # Telegram automatically renders these URLs as photos in the chat!
                hoodie_photos = json.dumps([
                    "https://images.unsplash.com/photo-1556821840-3a63f95609a7?q=80&w=800",
                    "https://images.unsplash.com/photo-1572495641004-28421ae52e52?q=80&w=800"
                ])
                cargo_photos = json.dumps([
                    "https://images.unsplash.com/photo-1624378439575-d8705ad7ae80?q=80&w=800"
                ])
                nike_photos = json.dumps([
                    "https://images.unsplash.com/photo-1542291026-7eec264c27ff?q=80&w=800",
                    "https://images.unsplash.com/photo-1605348532760-6753d2c43329?q=80&w=800"
                ])
                boots_photos = json.dumps([
                    "https://images.unsplash.com/photo-1608256246200-53e635b5b65f?q=80&w=800"
                ])
                watch_photos = json.dumps([
                    "https://images.unsplash.com/photo-1524805444758-089113d48a6d?q=80&w=800",
                    "https://images.unsplash.com/photo-1523170335258-f5ed11844a49?q=80&w=800"
                ])
                glasses_photos = json.dumps([
                    "https://images.unsplash.com/photo-1511499767150-a48a237f0083?q=80&w=800"
                ])
                earbuds_photos = json.dumps([
                    "https://images.unsplash.com/photo-1590658268037-6bf12165a8df?q=80&w=800"
                ])

                # 3. ADD 7 PRODUCTS WITH PHOTOS, FEATURES, AND INLINE OPTIONS
                await db.executemany(
                    "INSERT INTO products (category_id, name, features, options, price, photos) VALUES (?, ?, ?, ?, ?, ?)",
                    [
                        # Category 1: Clothing
                        (1, "هودی نخ‌پنبه اورسایز", "جنس: ۱۰۰٪ پنبه توکرکی | تن‌خور لش و بسیار راحت | مناسب پاییز و زمستان", "سایز L (مشکی), سایز XL (مشکی), سایز L (سفید)", 680000, hoodie_photos),
                        (1, "شلوار کارگو کتان", "جنس: کتان سنگ‌شور درجه یک | ۶ جیب کاربردی | دوخت صنعتی", "سایز ۳۰, سایز ۳۲, سایز ۳۴, سایز ۳۶", 790000, cargo_photos),

                        # Category 2: Shoes
                        (2, "کتانی رانینگ نایکی (Air)", "کفی طبی فوق سبک | مناسب پیاده‌روی طولانی و باشگاه | تنفس‌پذیری بالا", "سایز ۴۱, سایز ۴۲, سایز ۴۳, سایز ۴۴", 1450000, nike_photos),
                        (2, "نیم‌بوت چرم مردانه", "چرم صنعتی درجه یک | زیره ترمو ضد لغزش | مناسب استایل کلاسیک و روزمره", "سایز ۴۰, سایز ۴۱, سایز ۴۲", 1850000, boots_photos),

                        # Category 3: Accessories
                        (3, "ساعت دیجیتال کاسیو مشکی", "ضد آب تا ۵۰ متر | دارای کرنومتر، آلارم و تقویم | بند رزین بسیار مقاوم", "مدل کلاسیک مشکی, مدل بند استیل", 950000, watch_photos),
                        (3, "عینک آفتابی وینتیج", "لنز UV400 | فریم فلزی سبک | طراحی کلاسیک و جذاب", "فریم طلایی (لنز دودی), فریم مشکی", 450000, glasses_photos),

                        # Category 4: Digital
                        (4, "هندزفری بلوتوثی پرو", "کیفیت صدای Hi-Fi | نگهداری شارژ تا ۶ ساعت | دارای نویز کنسلینگ", "رنگ سفید, رنگ مشکی", 1100000, earbuds_photos)
                    ]
                )
            await db.commit()
    except Exception as e:
        print(f"Database Error: {e}")
# ==========================================
# 🏠 MAIN MENU & UNIVERSAL CANCEL (WITH STATE OVERRIDE)
# ==========================================
@dp.message(StateFilter("*"), CommandStart())
async def start_cmd(msg: Message, state: FSMContext):
    await state.clear()
    welcome_txt = (
        f"سلام <b>{html.escape(msg.from_user.first_name)}</b> عزیز! 🌹\n"
        f"به <b>فروشگاه هوشمند ما</b> خوش آمدید.\n\n"
        f"✨ در این ربات می‌توانید محصولات را به تفکیک دسته‌بندی ببینید، سایز دلخواهتان را با یک کلیک به سبد خرید اضافه کنید و سفارش خود را آنی ثبت نمایید.\n\n"
        f"👇 <b>لطفا از منوی زیر انتخاب کنید:</b>"
    )
    await msg.answer(welcome_txt, reply_markup=await main_menu_keyboard(msg.from_user.id))

@dp.message(StateFilter(OrderState), F.text == "🔙 انصراف و بازگشت")
async def customer_cancel_action(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer(
        "❌ عملیات لغو شد و به منوی اصلی بازگشتید.",
        reply_markup=await main_menu_keyboard(msg.from_user.id)
    )

# ==========================================
# 🗂️ CATEGORIES & 1-TAP PRODUCT CARDS
# ==========================================
async def render_categories_inline():
    builder = InlineKeyboardBuilder()
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("""
                              SELECT c.id, c.name, COUNT(p.id)
                              FROM categories c
                                       LEFT JOIN products p ON c.id = p.category_id
                              GROUP BY c.id
                              """) as cursor:
            cats = await cursor.fetchall()

    if not cats:
        return None

    for cat_id, name, count in cats:
        builder.button(text=f"{name} ({count} کالا)", callback_data=f"cat_{cat_id}")
    builder.adjust(1)
    return builder.as_markup()

@dp.message(StateFilter("*"), F.text == "🛍 دسته‌بندی محصولات")
async def show_categories(msg: Message, state: FSMContext):
    await state.clear()
    markup = await render_categories_inline()
    if not markup:
        await msg.answer("در حال حاضر هیچ دسته‌بندی در فروشگاه ثبت نشده است. 🚫")
        return
    await msg.answer("📁 <b>لطفا دسته‌بندی مورد نظر خود را انتخاب کنید:</b>", reply_markup=markup)

@dp.callback_query(F.data == "back_to_cats")
async def back_to_categories_cb(callback: CallbackQuery):
    markup = await render_categories_inline()
    if markup:
        await callback.message.answer("📁 <b>لطفا دسته‌بندی مورد نظر خود را انتخاب کنید:</b>", reply_markup=markup)
    await callback.answer()

def build_product_main_keyboard(p_id: int, photo_count: int):
    builder = InlineKeyboardBuilder()
    builder.button(text="🛒 انتخاب سایز / افزودن به سبد", callback_data=f"selopt_{p_id}")
    if photo_count > 1:
        builder.button(text=f"🖼 مشاهده گالری تصاویر ({photo_count} عکس)", callback_data=f"album_{p_id}")
    builder.button(text="🔙 بازگشت به دسته‌بندی‌ها", callback_data="back_to_cats")
    builder.adjust(1)
    return builder.as_markup()

@dp.callback_query(F.data.startswith("cat_"))
async def show_products_in_category(callback: CallbackQuery):
    cat_id = callback.data.split('_')[1]
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT id, name, features, options, price, photos FROM products WHERE category_id = ?", (cat_id,)) as cursor:
            products = await cursor.fetchall()

    if not products:
        await callback.answer("محصولی در این دسته‌بندی یافت نشد! 🚫", show_alert=True)
        return

    await callback.message.delete()

    for p_id, name, features, options, price, photos_json in products:
        photos = json.loads(photos_json) if photos_json else []
        markup = build_product_main_keyboard(p_id, len(photos))

        text = (
            f"🔸 <b>{name}</b>\n"
            f"〰️〰️〰️〰️〰️〰️〰️〰️\n"
            f"📋 <b>مشخصات:</b> {features}\n"
            f"🎨 <b>موجودی:</b> {options}\n\n"
            f"💰 <b>قیمت:</b> {price:,} تومان"
        )

        if not photos:
            await callback.message.answer(text=text, reply_markup=markup)
        else:
            await callback.message.answer_photo(photo=photos[0], caption=text, reply_markup=markup)

    await callback.answer()

@dp.callback_query(F.data.startswith("album_"))
async def show_product_album(callback: CallbackQuery):
    p_id = callback.data.split('_')[1]
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT name, photos FROM products WHERE id = ?", (p_id,)) as cursor:
            row = await cursor.fetchone()

    if not row:
        await callback.answer("محصول یافت نشد!", show_alert=True)
        return

    name, photos_json = row
    photos = json.loads(photos_json) if photos_json else []

    if len(photos) <= 1:
        await callback.answer("تصویر دیگری ثبت نشده است.", show_alert=True)
        return

    media_group = [
        InputMediaPhoto(media=file_id, caption=f"🖼 آلبوم تصاویر: <b>{name}</b>" if idx == 0 else None)
        for idx, file_id in enumerate(photos)
    ]
    await callback.message.answer_media_group(media=media_group)
    await callback.answer()

# ==========================================
# 🎨 1-TAP INLINE ATTRIBUTE SELECTION
# ==========================================
@dp.callback_query(F.data.startswith("selopt_"))
async def show_inline_options(callback: CallbackQuery):
    p_id = int(callback.data.split('_')[1])
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT options FROM products WHERE id = ?", (p_id,)) as cursor:
            row = await cursor.fetchone()

    if not row:
        await callback.answer("محصول یافت نشد!", show_alert=True)
        return

    raw_opts = [opt.strip() for opt in row[0].split(",") if opt.strip()]

    if len(raw_opts) <= 1:
        chosen = raw_opts[0] if raw_opts else "تک سایز"
        await add_item_to_db_cart(callback.from_user.id, p_id, chosen)
        await callback.answer(f"✅ «{chosen}» به سبد خرید اضافه شد!", show_alert=False)
        await callback.message.answer(
            f"✅ محصول به سبد خرید اضافه شد! (انتخاب: <b>{chosen}</b>)",
            reply_markup=await main_menu_keyboard(callback.from_user.id)
        )
        return

    builder = InlineKeyboardBuilder()
    for idx, opt in enumerate(raw_opts):
        builder.button(text=f"🔹 {opt}", callback_data=f"pick_{p_id}_{idx}")
    builder.button(text="🔙 بازگشت", callback_data=f"cancelopt_{p_id}")
    builder.adjust(2)

    await callback.message.edit_reply_markup(reply_markup=builder.as_markup())
    await callback.answer("لطفا سایز یا مدل مورد نظر را انتخاب کنید:")

@dp.callback_query(F.data.startswith("cancelopt_"))
async def cancel_option_selection(callback: CallbackQuery):
    p_id = int(callback.data.split('_')[1])
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT photos FROM products WHERE id = ?", (p_id,)) as cursor:
            row = await cursor.fetchone()
    photos = json.loads(row[0]) if row and row[0] else []
    await callback.message.edit_reply_markup(reply_markup=build_product_main_keyboard(p_id, len(photos)))
    await callback.answer()

@dp.callback_query(F.data.startswith("pick_"))
async def confirm_inline_option(callback: CallbackQuery):
    _, p_id_str, idx_str = callback.data.split('_')
    p_id, idx = int(p_id_str), int(idx_str)

    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT name, options, photos FROM products WHERE id = ?", (p_id,)) as cursor:
            row = await cursor.fetchone()

    if not row:
        await callback.answer("محصول یافت نشد!", show_alert=True)
        return

    name, opts_str, photos_json = row
    raw_opts = [opt.strip() for opt in opts_str.split(",") if opt.strip()]
    chosen = raw_opts[idx] if idx < len(raw_opts) else "معمولی"
    photos = json.loads(photos_json) if photos_json else []

    await add_item_to_db_cart(callback.from_user.id, p_id, chosen)

    await callback.message.edit_reply_markup(reply_markup=build_product_main_keyboard(p_id, len(photos)))
    await callback.answer(f"✅ {name} ({chosen}) به سبد خرید اضافه شد!", show_alert=False)
    await callback.message.answer(
        f"✅ <b>{name}</b> (<i>{chosen}</i>) به سبد خرید شما اضافه شد!",
        reply_markup=await main_menu_keyboard(callback.from_user.id)
    )

async def add_item_to_db_cart(user_id: int, product_id: int, chosen_option: str):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
                "SELECT id, quantity FROM cart WHERE user_id = ? AND product_id = ? AND options = ?",
                (user_id, product_id, chosen_option)
        ) as cursor:
            existing = await cursor.fetchone()

        if existing:
            await db.execute("UPDATE cart SET quantity = quantity + 1 WHERE id = ?", (existing[0],))
        else:
            await db.execute(
                "INSERT INTO cart (user_id, product_id, options, quantity) VALUES (?, ?, ?, 1)",
                (user_id, product_id, chosen_option)
            )
        await db.commit()

# ==========================================
# 🛒 SMART CART WITH QUANTITY CONTROLS (+/-)
# ==========================================
async def render_cart(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("""
                              SELECT cart.id, products.name, cart.options, products.price, cart.quantity
                              FROM cart
                                       JOIN products ON cart.product_id = products.id
                              WHERE cart.user_id = ?
                              """, (user_id,)) as cursor:
            cart_items = await cursor.fetchall()

    if not cart_items:
        return None, None

    total = 0
    text = "<b>🛒 سبد خرید شما:</b>\n〰️〰️〰️〰️〰️〰️〰️〰️\n"
    builder = InlineKeyboardBuilder()

    for cart_id, name, options, price, qty in cart_items:
        line_total = price * qty
        total += line_total
        text += (
            f"🔸 <b>{name}</b> | <i>{options}</i>\n"
            f"   🔢 تعداد: <b>{qty} عدد</b> × {price:,} = <b>{line_total:,} تومان</b>\n\n"
        )
        builder.button(text="➕", callback_data=f"cartqty_{cart_id}_inc")
        builder.button(text=f"🗑 {name[:12]} ({qty})", callback_data=f"delcart_{cart_id}")
        builder.button(text="➖", callback_data=f"cartqty_{cart_id}_dec")

    text += f"〰️〰️〰️〰️〰️〰️〰️〰️\n💳 <b>مبلغ کل قابل پرداخت:</b> {total:,} تومان"

    row_sizes = [3] * len(cart_items) + [1, 1]
    builder.button(text="🗑 خالی کردن کل سبد خرید", callback_data="clear_cart")
    builder.button(text="✅ تایید و ادامه جهت پرداخت", callback_data=f"checkout_{total}")
    builder.adjust(*row_sizes)

    return text, builder.as_markup()

@dp.message(StateFilter("*"), F.text.startswith("🛒 سبد خرید من"))
async def view_cart(msg: Message, state: FSMContext):
    await state.clear()
    text, markup = await render_cart(msg.from_user.id)
    if not text:
        await msg.answer(
            "سبد خرید شما در حال حاضر خالی است. 🛒\n"
            "برای مشاهده کالاها، روی <b>«🛍 دسته‌بندی محصولات»</b> بزنید.",
            reply_markup=await main_menu_keyboard(msg.from_user.id)
        )
        return
    await msg.answer(text, reply_markup=markup)

@dp.callback_query(F.data.startswith("cartqty_"))
async def change_cart_qty(callback: CallbackQuery):
    _, cart_id_str, action = callback.data.split('_')
    cart_id = int(cart_id_str)

    async with aiosqlite.connect(DB_PATH) as db:
        if action == "inc":
            await db.execute("UPDATE cart SET quantity = quantity + 1 WHERE id = ? AND user_id = ?", (cart_id, callback.from_user.id))
        elif action == "dec":
            async with db.execute("SELECT quantity FROM cart WHERE id = ? AND user_id = ?", (cart_id, callback.from_user.id)) as cur:
                row = await cur.fetchone()
            if row and row[0] > 1:
                await db.execute("UPDATE cart SET quantity = quantity - 1 WHERE id = ?", (cart_id,))
            else:
                await db.execute("DELETE FROM cart WHERE id = ?", (cart_id,))
        await db.commit()

    text, markup = await render_cart(callback.from_user.id)
    if not text:
        await callback.message.edit_text("سبد خرید شما خالی شد. 🛒")
        await callback.message.answer("سبد خرید بروزرسانی شد.", reply_markup=await main_menu_keyboard(callback.from_user.id))
    else:
        await callback.message.edit_text(text, reply_markup=markup)
    await callback.answer()

@dp.callback_query(F.data.startswith("delcart_"))
async def delete_single_cart_item(callback: CallbackQuery):
    cart_id = callback.data.split('_')[1]
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM cart WHERE id = ? AND user_id = ?", (cart_id, callback.from_user.id))
        await db.commit()

    text, markup = await render_cart(callback.from_user.id)
    if not text:
        await callback.message.edit_text("سبد خرید شما خالی شد. 🛒")
    else:
        await callback.message.edit_text(text, reply_markup=markup)
    await callback.message.answer("سبد خرید بروزرسانی شد.", reply_markup=await main_menu_keyboard(callback.from_user.id))
    await callback.answer("آیتم حذف شد.")

@dp.callback_query(F.data == "clear_cart")
async def clear_entire_cart(callback: CallbackQuery):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM cart WHERE user_id = ?", (callback.from_user.id,))
        await db.commit()
    await callback.message.edit_text("🗑 سبد خرید شما به طور کامل خالی شد.")
    await callback.message.answer("سبد خرید بروزرسانی شد.", reply_markup=await main_menu_keyboard(callback.from_user.id))
    await callback.answer()

# ==========================================
# 👨‍💻 INTERACTIVE DEMO FOR INSTAGRAM SHOP OWNERS
# ==========================================
@dp.message(StateFilter("*"), F.text == "👨‍💻 تست پنل مدیریت (ویژه صاحبان پیج)")
async def shop_owner_demo_mode(msg: Message, state: FSMContext):
    await state.clear()
    text = (
        "🌟 <b>به بخش ویژه صاحبان فروشگاه‌های اینستاگرامی خوش آمدید!</b>\n"
        "〰️〰️〰️〰️〰️〰️〰️〰️〰️\n"
        "وقتی مشتری در این ربات خرید می‌کند، <b>فیش واریزی، آدرس، شماره تماس و اقلام سفارش</b> در یک تیکت منظم مستقیماً برای شما (ادمین) ارسال می‌شود.\n\n"
        "✨ <b>قابلیت‌های پنل مدیریت شما:</b>\n"
        "1️⃣ تایید یا رد فیش واریزی با <b>یک کلیک</b> (همراه با پیام خودکار به مشتری)\n"
        "2️⃣ ارسال <b>کد رهگیری پستی</b> با یک کلیک\n"
        "3️⃣ افزودن، ویرایش قیمت و حذف محصولات و دسته‌بندی‌ها مستقیماً داخل تلگرام (بدون نیاز به لپ‌تاپ)\n\n"
        "👇 <b>همین الان روی دکمه زیر بزنید تا یک «تیکت سفارش آزمایشی» برایتان ارسال شود و خودتان دکمه‌های مدیریت سفارش را تست کنید!</b>"
    )
    builder = InlineKeyboardBuilder()
    builder.button(text="🚀 دریافت تیکت سفارش آزمایشی (تست زنده)", callback_data="send_demo_ticket")
    builder.button(text="💬 سفارش ساخت ربات مشابه برای پیج شما", url=f"https://t.me/{ADMIN_USERNAME}")
    builder.adjust(1)
    await msg.answer(text, reply_markup=builder.as_markup())

@dp.callback_query(F.data == "send_demo_ticket")
async def trigger_demo_ticket(callback: CallbackQuery):
    user_id = callback.from_user.id
    demo_ticket = (
        "🧪 <b>[پیش‌نمایش تیکت مدیریت سفارش]</b>\n"
        "🆕 <b>سفارش جدید ثبت شد!</b> 🎉\n"
        "〰️〰️〰️〰️〰️〰️〰️〰️〰️\n"
        "🛒 <b>اقلام سفارش:</b>\n"
        "▫️ هودی نخ‌پنبه اورسایز | <i>سایز XL (مشکی)</i> (۱ عدد)\n"
        "〰️〰️〰️〰️〰️〰️〰️〰️〰️\n"
        "💰 <b>مبلغ کل:</b> ۶۸۰,۰۰۰ تومان\n\n"
        f"👤 <b>گیرنده:</b> {html.escape(callback.from_user.first_name)} (مشتری آزمایشی)\n"
        "📱 <b>موبایل:</b> <code>09123456789</code>\n"
        "📍 <b>آدرس:</b> تهران، خیابان ولیعصر، کوچه نمونه، پلاک ۱۲\n"
        "📮 <b>کد پستی:</b> <code>1415563111</code>\n\n"
        "👇 <b>شما الان در نقش مدیر فروشگاه هستید! روی دکمه تایید یا رد کلیک کنید تا ببینید چه اتفاقی می‌افتد:</b>"
    )
    admin_builder = InlineKeyboardBuilder()
    admin_builder.button(text="✅ تایید فیش و سفارش", callback_data=f"order_approve_{user_id}")
    admin_builder.button(text="❌ رد سفارش", callback_data=f"order_reject_{user_id}")
    admin_builder.button(text="💬 چت مستقیم با مشتری", url=f"tg://user?id={user_id}")
    admin_builder.adjust(2, 1)

    await callback.message.answer(demo_ticket, reply_markup=admin_builder.as_markup())
    await callback.answer("تیکت آزمایشی ارسال شد! دکمه‌های زیر آن را امتحان کنید.")

# ==========================================
# 📞 SUPPORT SECTION
# ==========================================
@dp.message(StateFilter("*"), F.text == "📞 پشتیبانی و راهنما")
async def support(msg: Message, state: FSMContext):
    await state.clear()
    text = (
        "<b>📞 پشتیبانی و راهنمای خرید</b>\n"
        "〰️〰️〰️〰️〰️〰️〰️〰️〰️\n"
        "• تمامی سفارش‌ها ظرف ۲۴ الی ۴۸ ساعت کاری تحویل پست یا تیپاکس می‌گردند.\n"
        "• کد رهگیری مرسوله بلافاصله پس از ارسال، از طریق همین ربات برایتان پیامک خواهد شد.\n\n"
        "در صورت نیاز به مشاوره سایزبندی یا ارتباط مستقیم با مدیریت، روی دکمه زیر کلیک کنید: 👇"
    )
    builder = InlineKeyboardBuilder()
    builder.button(text="👨‍💻 گفتگو با پشتیبانی فروشگاه", url=f"https://t.me/{ADMIN_USERNAME}")
    await msg.answer(text, reply_markup=builder.as_markup())

# ==========================================
# 🛍️ STEP-BY-STEP CHECKOUT FUNNEL
# ==========================================
@dp.callback_query(F.data.startswith("checkout_"))
async def checkout(callback: CallbackQuery, state: FSMContext):
    # Verify cart is not empty in DB before starting checkout
    current_count = await get_cart_count(callback.from_user.id)
    if current_count == 0:
        await callback.answer("سبد خرید شما خالی است!", show_alert=True)
        return

    total = int(callback.data.split('_')[1])
    text = (
        f"<b>💳 پرداخت و تکمیل سفارش</b>\n"
        f"〰️〰️〰️〰️〰️〰️〰️〰️〰️\n"
        f"لطفا مبلغ <b>{total:,} تومان</b> را به شماره کارت زیر واریز نمایید:\n\n"
        f"💳 <code>{CARD_NUMBER}</code>\n"
        f"👤 به نام: <b>{CARD_HOLDER}</b>\n"
        f"<i>(با ضربه روی شماره کارت، خودکار کپی می‌شود)</i>\n\n"
        f"📸 <b>مرحله ۱ از ۵:</b>\n"
        f"لطفا همین الان یک <b>عکس یا اسکرین‌شات از فیش واریزی</b> خود ارسال کنید:"
    )
    await callback.message.delete()
    await callback.message.answer(text, reply_markup=cancel_keyboard())
    await state.set_state(OrderState.waiting_for_receipt)
    await callback.answer()

# 1. RECEIPT
@dp.message(OrderState.waiting_for_receipt, F.photo)
async def process_receipt(msg: Message, state: FSMContext):
    await state.update_data(receipt_photo=msg.photo[-1].file_id)
    await msg.answer(
        "✅ تصویر فیش واریزی دریافت شد.\n\n"
        "👤 <b>مرحله ۲ از ۵:</b>\n"
        "لطفا <b>نام و نام خانوادگی</b> تحویل‌گیرنده را کامل تایپ کنید:",
        reply_markup=cancel_keyboard()
    )
    await state.set_state(OrderState.waiting_for_name)

@dp.message(OrderState.waiting_for_receipt)
async def process_receipt_error(msg: Message):
    await msg.answer("❌ <b>خطا:</b> لطفا فقط یک <b>عکس</b> از فیش واریزی ارسال کنید (یا روی 🔙 انصراف و بازگشت بزنید).")

# 2. NAME
@dp.message(OrderState.waiting_for_name, F.text)
async def process_name(msg: Message, state: FSMContext):
    await state.update_data(name=html.escape(msg.text.strip()))
    await msg.answer(
        "✅ نام ثبت شد.\n\n"
        "📱 <b>مرحله ۳ از ۵:</b>\n"
        "روی دکمه <b>«📱 ارسال خودکار شماره تلگرام من»</b> در پایین صفحه بزنید، و یا شماره موبایل ۱۱ رقمی خود را تایپ کنید:",
        reply_markup=phone_request_keyboard()
    )
    await state.set_state(OrderState.waiting_for_phone)

@dp.message(OrderState.waiting_for_name)
async def process_name_error(msg: Message):
    await msg.answer("❌ <b>خطا:</b> لطفا نام و نام خانوادگی را به صورت متنی تایپ کنید.")

# 3. PHONE
@dp.message(OrderState.waiting_for_phone, F.contact)
async def process_phone_contact(msg: Message, state: FSMContext):
    raw_phone = msg.contact.phone_number.replace("+", "")
    if raw_phone.startswith("98"):
        raw_phone = "0" + raw_phone[2:]
    await state.update_data(phone=raw_phone)
    await msg.answer(
        f"✅ شماره تماس (<code>{raw_phone}</code>) ثبت شد.\n\n"
        "📍 <b>مرحله ۴ از ۵:</b>\n"
        "لطفا <b>آدرس دقیق پستی</b> (استان، شهر، خیابان، کوچه، پلاک و واحد) را تایپ کنید:",
        reply_markup=cancel_keyboard()
    )
    await state.set_state(OrderState.waiting_for_address)

@dp.message(OrderState.waiting_for_phone, F.text)
async def process_phone_text(msg: Message, state: FSMContext):
    phone = to_english_digits(msg.text)
    if not phone.isdigit() or not phone.startswith("09") or len(phone) != 11:
        await msg.answer("❌ <b>شماره موبایل نامعتبر است!</b>\nلطفا شماره را ۱۱ رقمی (مثال: ۰۹۱۲۳۴۵۶۷۸۹) وارد کنید یا از دکمه ارسال خودکار شماره استفاده نمایید:")
        return
    await state.update_data(phone=phone)
    await msg.answer(
        "✅ شماره تماس ثبت شد.\n\n"
        "📍 <b>مرحله ۴ از ۵:</b>\n"
        "لطفا <b>آدرس دقیق پستی</b> (استان، شهر، خیابان، کوچه، پلاک و واحد) را تایپ کنید:",
        reply_markup=cancel_keyboard()
    )
    await state.set_state(OrderState.waiting_for_address)

@dp.message(OrderState.waiting_for_phone)
async def process_phone_error(msg: Message):
    await msg.answer("❌ <b>خطا:</b> لطفا شماره موبایل را تایپ کنید یا روی دکمه «📱 ارسال خودکار شماره» بزنید.")

# 4. ADDRESS
@dp.message(OrderState.waiting_for_address, F.text)
async def process_address(msg: Message, state: FSMContext):
    await state.update_data(address=html.escape(msg.text.strip()))
    await msg.answer(
        "✅ آدرس ثبت شد.\n\n"
        "📮 <b>مرحله آخر (۵ از ۵):</b>\n"
        "لطفا <b>کد پستی ۱۰ رقمی</b> خود را ارسال کنید:\n"
        "<i>(در صورتی که کد پستی ندارید، کلمه «ندارد» را بفرستید)</i>",
        reply_markup=cancel_keyboard()
    )
    await state.set_state(OrderState.waiting_for_postal_code)

@dp.message(OrderState.waiting_for_address)
async def process_address_error(msg: Message):
    await msg.answer("❌ <b>خطا:</b> لطفا آدرس پستی را به صورت متنی تایپ کنید.")

# 5. POSTAL CODE & FINALIZE
@dp.message(OrderState.waiting_for_postal_code, F.text)
async def process_postal_code(msg: Message, state: FSMContext):
    user_id = msg.from_user.id
    user_data = await state.get_data()
    postal = html.escape(to_english_digits(msg.text.strip()))

    cart_items_text = ""
    total_price = 0
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("""
                              SELECT products.name, cart.options, products.price, cart.quantity
                              FROM cart
                                       JOIN products ON cart.product_id = products.id
                              WHERE cart.user_id = ?
                              """, (user_id,)) as cursor:
            items = await cursor.fetchall()

        if not items:
            await state.clear()
            await msg.answer("❌ سبد خرید شما خالی است!", reply_markup=await main_menu_keyboard(user_id))
            return

        for name, options, price, qty in items:
            line_total = price * qty
            cart_items_text += f"\n▫️ {name} | <i>{options}</i> ({qty} عدد) — {line_total:,} ت"
            total_price += line_total

        await db.execute("DELETE FROM cart WHERE user_id = ?", (user_id,))
        await db.commit()

    admin_text = (
        "🆕 <b>سفارش جدید ثبت شد!</b> 🎉\n"
        "〰️〰️〰️〰️〰️〰️〰️〰️〰️\n"
        f"🛒 <b>اقلام سفارش:</b>{cart_items_text}\n"
        "〰️〰️〰️〰️〰️〰️〰️〰️〰️\n"
        f"💰 <b>مبلغ کل:</b> {total_price:,} تومان\n\n"
        f"👤 <b>گیرنده:</b> {user_data['name']}\n"
        f"📱 <b>موبایل:</b> <code>{user_data['phone']}</code>\n"
        f"📍 <b>آدرس:</b> {user_data['address']}\n"
        f"📮 <b>کد پستی:</b> <code>{postal}</code>\n"
        f"🆔 <b>آیدی مشتری:</b> <code>{user_id}</code>"
    )

    admin_builder = InlineKeyboardBuilder()
    admin_builder.button(text="✅ تایید فیش و سفارش", callback_data=f"order_approve_{user_id}")
    admin_builder.button(text="❌ رد سفارش", callback_data=f"order_reject_{user_id}")
    admin_builder.button(text="💬 چت مستقیم با مشتری", url=f"tg://user?id={user_id}")
    admin_builder.adjust(2, 1)

    await bot.send_photo(
        chat_id=ADMIN_ID,
        photo=user_data['receipt_photo'],
        caption=admin_text,
        reply_markup=admin_builder.as_markup()
    )

    await state.clear()
    await msg.answer(
        "🎉 <b>سفارش شما با موفقیت ثبت شد!</b>\n\n"
        "اطلاعات و فیش واریزی شما برای مدیریت ارسال گردید. به محض تایید فیش، پیام تاییدیه و کد رهگیری پستی از طریق همین ربات برایتان ارسال خواهد شد. 📦\n\n"
        "از خرید و اعتماد شما سپاسگزاریم! ❤️",
        reply_markup=await main_menu_keyboard(user_id)
    )

@dp.message(OrderState.waiting_for_postal_code)
async def process_postal_code_error(msg: Message):
    await msg.answer("❌ <b>خطا:</b> لطفا کد پستی را به صورت متنی وارد کنید.")

# ==========================================
# ⚙️ MAIN LOOP
# ==========================================
async def main():
    await init_db()
    await dp.start_polling(bot)

if __name__ == '__main__':
    import sys
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())