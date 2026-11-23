import json
import html
import aiosqlite
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command, StateFilter
from aiogram.utils.keyboard import ReplyKeyboardBuilder, InlineKeyboardBuilder
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from config import (
    ADMIN_ID, DB_PATH, to_english_digits, progress_bar,
    main_menu_keyboard, cancel_keyboard, admin_main_keyboard
)

admin_router = Router()


# ==========================================
# 🧠 ADMIN FSM STATES
# ==========================================
class AdminState(StatesGroup):
    # Categories
    waiting_for_new_cat = State()
    waiting_for_edit_cat_name = State()

    # Add Product
    waiting_for_new_name = State()
    waiting_for_new_features = State()
    waiting_for_new_options = State()
    waiting_for_new_price = State()
    waiting_for_new_photos = State()

    # Edit Product
    waiting_for_edit_prod_value = State()
    waiting_for_edit_prod_photos = State()

    # Tracking Code
    waiting_for_tracking_code = State()


def photo_upload_keyboard():
    builder = ReplyKeyboardBuilder()
    builder.button(text="✅ اتمام و ذخیره نهایی")
    builder.button(text="🔙 انصراف و بازگشت")
    builder.adjust(1)
    return builder.as_markup(
        resize_keyboard=True,
        input_field_placeholder="عکس بفرستید یا ذخیره نهایی را بزنید..."
    )


# ==========================================
# 🛡️ MAIN ADMIN NAVIGATION & CANCEL
# ==========================================
@admin_router.message(StateFilter("*"), Command("admin"))
async def admin_panel(msg: Message, state: FSMContext):
    await state.clear()
    badge = "🔑 دسترسی مدیر اصلی" if msg.from_user.id == ADMIN_ID else "🧪 حالت پیش‌نمایش (تست رایگان صاحبان پیج)"
    await msg.answer(
        f"👨‍💻 <b>پنل مدیریت فروشگاه</b>\n"
        f"<blockquote>{badge}\n"
        f"• مدیریت کامل دسته‌بندی‌ها و محصولات\n"
        f"• تست زنده تایید فیش و ارسال کد رهگیری</blockquote>\n"
        f"از منوی پایین بخش مورد نظر را انتخاب کنید:",
        reply_markup=admin_main_keyboard()
    )


@admin_router.message(StateFilter("*"), F.text == "🏠 خروج به نمای مشتری")
async def exit_admin(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer(
        "🏠 به نمای اصلی فروشگاه (مشتری) بازگشتید.",
        reply_markup=await main_menu_keyboard(msg.from_user.id)
    )


@admin_router.message(StateFilter(AdminState), F.text == "🔙 انصراف و بازگشت")
async def admin_cancel_action(msg: Message, state: FSMContext):
    await state.clear()
    await msg.answer("❌ عملیات لغو شد.", reply_markup=admin_main_keyboard())


# ==========================================
# 📁 CATEGORY MANAGEMENT
# ==========================================
async def render_category_admin_menu():
    builder = InlineKeyboardBuilder()
    builder.button(text="🟢 افزودن دسته‌بندی جدید", callback_data="admin_cat_add")
    builder.button(text="🔵 ویرایش نام دسته‌بندی", callback_data="admin_cat_edit_list")
    builder.button(text="🔴 حذف دسته‌بندی", callback_data="admin_cat_del_list")
    builder.adjust(1)
    return "📁 <b>مدیریت دسته‌بندی‌ها</b>\n<blockquote>یکی از عملیات زیر را انتخاب کنید:</blockquote>", builder.as_markup()


@admin_router.message(StateFilter("*"), F.text == "📁 دسته‌بندی‌ها")
async def manage_categories(msg: Message, state: FSMContext):
    await state.clear()
    text, markup = await render_category_admin_menu()
    await msg.answer(text, reply_markup=markup)


@admin_router.callback_query(F.data == "admin_cat_menu")
async def back_to_cat_menu(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    text, markup = await render_category_admin_menu()
    await callback.message.edit_text(text, reply_markup=markup)
    await callback.answer()


# 1. Add Category
@admin_router.callback_query(F.data == "admin_cat_add")
async def add_cat_start(callback: CallbackQuery, state: FSMContext):
    await callback.message.delete()
    await callback.message.answer(
        "✏️ <b>نام دسته‌بندی جدید</b> را ارسال کنید:\n"
        "<i>(مثال: 👔 پوشاک مردانه)</i>",
        reply_markup=cancel_keyboard()
    )
    await state.set_state(AdminState.waiting_for_new_cat)
    await callback.answer()


@admin_router.message(AdminState.waiting_for_new_cat, F.text)
async def add_cat_save(msg: Message, state: FSMContext):
    clean_name = html.escape(msg.text.strip())

    if msg.from_user.id != ADMIN_ID:
        await state.clear()
        await msg.answer(
            f"🟢 <b>ثبت دسته‌بندی با موفقیت شبیه‌سازی شد!</b>\n"
            f"<blockquote>📁 <b>{clean_name}</b></blockquote>\n"
            f"<i>در ربات اختصاصی فروشگاه شما، این دسته‌بندی بلافاصله در منوی مشتریان نمایش داده می‌شود.</i>",
            reply_markup=admin_main_keyboard()
        )
        return

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT INTO categories (name) VALUES (?)", (clean_name,))
        await db.commit()
    await state.clear()
    await msg.answer(f"✅ دسته‌بندی <b>{clean_name}</b> با موفقیت اضافه شد!", reply_markup=admin_main_keyboard())


# 2. Edit Category
@admin_router.callback_query(F.data == "admin_cat_edit_list")
async def edit_cat_list(callback: CallbackQuery):
    builder = InlineKeyboardBuilder()
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT id, name FROM categories") as cursor:
            cats = await cursor.fetchall()

    if not cats:
        await callback.answer("هیچ دسته‌بندی وجود ندارد!", show_alert=True)
        return

    for cat_id, name in cats:
        builder.button(text=f"🔵 {name}", callback_data=f"editcat_{cat_id}")
    builder.button(text="🔙 بازگشت", callback_data="admin_cat_menu")
    builder.adjust(1)
    await callback.message.edit_text("کدام دسته‌بندی را می‌خواهید ویرایش کنید؟", reply_markup=builder.as_markup())
    await callback.answer()


@admin_router.callback_query(F.data.startswith("editcat_"))
async def edit_cat_prompt(callback: CallbackQuery, state: FSMContext):
    cat_id = callback.data.split('_')[1]
    await state.update_data(edit_cat_id=cat_id)
    await callback.message.delete()
    await callback.message.answer("✏️ <b>نام جدید</b> این دسته‌بندی را ارسال کنید:", reply_markup=cancel_keyboard())
    await state.set_state(AdminState.waiting_for_edit_cat_name)
    await callback.answer()


@admin_router.message(AdminState.waiting_for_edit_cat_name, F.text)
async def edit_cat_save(msg: Message, state: FSMContext):
    data = await state.get_data()
    clean_name = html.escape(msg.text.strip())

    if msg.from_user.id != ADMIN_ID:
        await state.clear()
        await msg.answer(
            f"🔵 <b>ویرایش دسته‌بندی با موفقیت شبیه‌سازی شد!</b>\n"
            f"<blockquote>📁 نام جدید: <b>{clean_name}</b></blockquote>\n"
            f"<i>در ربات اختصاصی شما، نام دسته بلافاصله تغییر می‌کند.</i>",
            reply_markup=admin_main_keyboard()
        )
        return

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE categories SET name = ? WHERE id = ?", (clean_name, data['edit_cat_id']))
        await db.commit()
    await state.clear()
    await msg.answer("✅ نام دسته‌بندی با موفقیت بروزرسانی شد!", reply_markup=admin_main_keyboard())


# 3. Delete Category
@admin_router.callback_query(F.data == "admin_cat_del_list")
async def del_cat_list(callback: CallbackQuery):
    builder = InlineKeyboardBuilder()
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT id, name FROM categories") as cursor:
            cats = await cursor.fetchall()

    if not cats:
        await callback.answer("هیچ دسته‌بندی وجود ندارد!", show_alert=True)
        return

    for cat_id, name in cats:
        builder.button(text=f"🔴 حذف: {name}", callback_data=f"delcat_{cat_id}")
    builder.button(text="🔙 بازگشت", callback_data="admin_cat_menu")
    builder.adjust(1)
    await callback.message.edit_text(
        "⚠️ <b>هشدار:</b> با حذف یک دسته‌بندی، تمام محصولات داخل آن نیز حذف می‌شوند!\nکدام دسته حذف شود؟",
        reply_markup=builder.as_markup()
    )
    await callback.answer()


@admin_router.callback_query(F.data.startswith("delcat_"))
async def del_cat_execute(callback: CallbackQuery):
    cat_id = callback.data.split('_')[1]
    text, markup = await render_category_admin_menu()

    if callback.from_user.id != ADMIN_ID:
        await callback.message.edit_text(
            "🧪 <b>[شبیه‌سازی دمو]</b> دستور حذف دسته‌بندی اجرا شد (در نسخه دمو داده‌های نمونه محافظت می‌شوند).\n\n" + text,
            reply_markup=markup
        )
        await callback.answer("شبیه‌سازی حذف انجام شد!")
        return

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM cart WHERE product_id IN (SELECT id FROM products WHERE category_id = ?)", (cat_id,))
        await db.execute("DELETE FROM products WHERE category_id = ?", (cat_id,))
        await db.execute("DELETE FROM categories WHERE id = ?", (cat_id,))
        await db.commit()

    await callback.message.edit_text("✅ دسته‌بندی و محصولات آن حذف شدند.\n\n" + text, reply_markup=markup)
    await callback.answer()


# ==========================================
# 📦 PRODUCT MANAGEMENT
# ==========================================
async def render_product_admin_menu():
    builder = InlineKeyboardBuilder()
    builder.button(text="🟢 افزودن محصول جدید", callback_data="admin_prod_add")
    builder.button(text="🔵 ویرایش محصولات", callback_data="admin_prod_edit_list")
    builder.button(text="🔴 حذف محصول", callback_data="admin_prod_del_list")
    builder.button(text="👁 مشاهده لیست محصولات هر دسته", callback_data="admin_prod_view_cats")
    builder.adjust(1)
    return "📦 <b>مدیریت محصولات</b>\n<blockquote>یکی از عملیات زیر را انتخاب کنید:</blockquote>", builder.as_markup()


@admin_router.message(StateFilter("*"), F.text == "📦 محصولات")
async def manage_products(msg: Message, state: FSMContext):
    await state.clear()
    text, markup = await render_product_admin_menu()
    await msg.answer(text, reply_markup=markup)


@admin_router.callback_query(F.data == "admin_prod_menu")
async def back_to_prod_menu(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    text, markup = await render_product_admin_menu()
    await callback.message.edit_text(text, reply_markup=markup)
    await callback.answer()


# 1. View Products by Category
@admin_router.callback_query(F.data == "admin_prod_view_cats")
async def view_prod_cats(callback: CallbackQuery):
    builder = InlineKeyboardBuilder()
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT id, name FROM categories") as cursor:
            cats = await cursor.fetchall()

    if not cats:
        await callback.answer("ابتدا یک دسته‌بندی بسازید!", show_alert=True)
        return

    for cat_id, name in cats:
        builder.button(text=name, callback_data=f"viewcat_{cat_id}")
    builder.button(text="🔙 بازگشت", callback_data="admin_prod_menu")
    builder.adjust(1)
    await callback.message.edit_text("📁 برای مشاهده محصولات، روی دسته‌بندی کلیک کنید:", reply_markup=builder.as_markup())
    await callback.answer()


@admin_router.callback_query(F.data.startswith("viewcat_"))
async def view_prod_list(callback: CallbackQuery):
    cat_id = callback.data.split('_')[1]
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT name, features, options, price, photos FROM products WHERE category_id = ?", (cat_id,)) as cursor:
            products = await cursor.fetchall()

    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 بازگشت به دسته‌ها", callback_data="admin_prod_view_cats")

    if not products:
        await callback.message.edit_text("📭 هیچ محصولی در این دسته‌بندی ثبت نشده است.", reply_markup=builder.as_markup())
        await callback.answer()
        return

    text = "📋 <b>لیست محصولات این دسته‌بندی:</b>\n\n"
    for name, features, options, price, photos_json in products:
        photo_count = len(json.loads(photos_json)) if photos_json else 0
        text += (
            f"<blockquote>🔸 <b>{name}</b>\n"
            f"📋 {features}\n"
            f"🎨 گزینه‌ها: {options}\n"
            f"💰 <b>{price:,} تومان</b> | 🖼 {photo_count} عکس</blockquote>\n"
        )
    await callback.message.edit_text(text, reply_markup=builder.as_markup())
    await callback.answer()


# 2. Add Product (5-Step Wizard)
@admin_router.callback_query(F.data == "admin_prod_add")
async def add_prod_select_cat(callback: CallbackQuery):
    builder = InlineKeyboardBuilder()
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT id, name FROM categories") as cursor:
            cats = await cursor.fetchall()

    if not cats:
        await callback.answer("ابتدا از بخش دسته‌بندی‌ها یک دسته بسازید!", show_alert=True)
        return

    for cat_id, name in cats:
        builder.button(text=name, callback_data=f"adminsetcat_{cat_id}")
    builder.button(text="🔙 بازگشت", callback_data="admin_prod_menu")
    builder.adjust(1)
    await callback.message.edit_text("📁 محصول جدید در کدام دسته‌بندی قرار بگیرد؟", reply_markup=builder.as_markup())
    await callback.answer()


@admin_router.callback_query(F.data.startswith("adminsetcat_"))
async def admin_set_cat(callback: CallbackQuery, state: FSMContext):
    cat_id = callback.data.split('_')[1]
    await state.update_data(new_cat_id=cat_id)
    await callback.message.delete()
    await callback.message.answer(
        f"{progress_bar(1, 5)}\n"
        f"📝 <b>نام محصول</b> را تایپ کنید:",
        reply_markup=cancel_keyboard()
    )
    await state.set_state(AdminState.waiting_for_new_name)
    await callback.answer()


@admin_router.message(AdminState.waiting_for_new_name, F.text)
async def admin_set_name(msg: Message, state: FSMContext):
    await state.update_data(new_name=html.escape(msg.text.strip()))
    await msg.answer(
        f"{progress_bar(2, 5)}\n"
        f"📋 <b>توضیحات و مشخصات محصول</b> را بنویسید:\n"
        f"<i>(مثال: جنس ۱۰۰٪ نخ‌پنبه | تن‌خور لش و راحت)</i>",
        reply_markup=cancel_keyboard()
    )
    await state.set_state(AdminState.waiting_for_new_features)


@admin_router.message(AdminState.waiting_for_new_features, F.text)
async def admin_set_features(msg: Message, state: FSMContext):
    await state.update_data(new_features=html.escape(msg.text.strip()))
    await msg.answer(
        f"{progress_bar(3, 5)}\n"
        f"🎨 <b>دکمه‌های انتخاب سایز یا رنگ</b> را با کاما (، یا ,) جدا کنید:\n"
        f"<blockquote>• مثال: <code>سایز M, سایز L, سایز XL</code>\n"
        f"• اگر محصول تک‌مدل است بنویسید: <code>تک سایز</code></blockquote>",
        reply_markup=cancel_keyboard()
    )
    await state.set_state(AdminState.waiting_for_new_options)


@admin_router.message(AdminState.waiting_for_new_options, F.text)
async def admin_set_options(msg: Message, state: FSMContext):
    opts = msg.text.replace("،", ",").strip()
    await state.update_data(new_options=html.escape(opts))
    await msg.answer(
        f"{progress_bar(4, 5)}\n"
        f"💰 <b>قیمت محصول</b> را به عدد (تومان) وارد کنید:\n"
        f"<i>(مثال: 450000 یا ۴۵۰۰۰۰)</i>",
        reply_markup=cancel_keyboard()
    )
    await state.set_state(AdminState.waiting_for_new_price)


@admin_router.message(AdminState.waiting_for_new_price, F.text)
async def admin_set_price(msg: Message, state: FSMContext):
    clean_price = to_english_digits(msg.text).replace(",", "")
    if not clean_price.isdigit():
        await msg.answer("❌ لطفا قیمت را فقط به صورت عدد وارد کنید (مثال: 450000):")
        return
    await state.update_data(new_price=int(clean_price), new_photos=[])
    await msg.answer(
        f"{progress_bar(5, 5)}\n"
        f"🖼 <b>تصاویر محصول</b> را ارسال کنید:\n"
        f"<blockquote>• می‌توانید تا ۱۰ عکس را پشت سر هم بفرستید\n"
        f"• در پایان روی <b>«✅ اتمام و ذخیره نهایی»</b> بزنید</blockquote>",
        reply_markup=photo_upload_keyboard()
    )
    await state.set_state(AdminState.waiting_for_new_photos)


@admin_router.message(AdminState.waiting_for_new_photos, F.photo)
async def admin_collect_new_photos(msg: Message, state: FSMContext):
    data = await state.get_data()
    photos = data.get("new_photos", [])
    if len(photos) >= 10:
        await msg.answer("⚠️ حداکثر ۱۰ عکس مجاز است!")
        return
    photos.append(msg.photo[-1].file_id)
    await state.update_data(new_photos=photos)
    await msg.answer(f"📸 عکس <b>{len(photos)}</b> دریافت شد! عکس بعدی را بفرستید یا روی «✅ اتمام و ذخیره نهایی» بزنید.")


@admin_router.message(AdminState.waiting_for_new_photos, F.text == "✅ اتمام و ذخیره نهایی")
async def admin_save_new_product(msg: Message, state: FSMContext):
    data = await state.get_data()
    photo_count = len(data.get("new_photos", []))

    if msg.from_user.id != ADMIN_ID:
        await state.clear()
        await msg.answer(
            f"🟢 <b>ثبت محصول با موفقیت شبیه‌سازی شد!</b>\n"
            f"<blockquote>📦 <b>{data['new_name']}</b>\n"
            f"💰 قیمت: <b>{data['new_price']:,} تومان</b> | 🖼 تصاویر: {photo_count} عدد</blockquote>\n"
            f"<i>در ربات اختصاصی فروشگاه شما، این محصول بلافاصله در دسته‌بندی مربوطه منتشر می‌شود.</i>",
            reply_markup=admin_main_keyboard()
        )
        return

    photos_json = json.dumps(data.get("new_photos", []))
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO products (category_id, name, features, options, price, photos) VALUES (?, ?, ?, ?, ?, ?)",
            (data['new_cat_id'], data['new_name'], data['new_features'], data['new_options'], data['new_price'], photos_json)
        )
        await db.commit()

    await state.clear()
    await msg.answer(
        f"✅ محصول <b>{data['new_name']}</b> با <b>{photo_count} تصویر</b> با موفقیت در فروشگاه ثبت شد!",
        reply_markup=admin_main_keyboard()
    )


@admin_router.message(AdminState.waiting_for_new_photos)
async def admin_photo_invalid(msg: Message):
    await msg.answer("❌ لطفا یک <b>عکس</b> بفرستید، یا روی دکمه <b>«✅ اتمام و ذخیره نهایی»</b> بزنید.")


# 3. Edit Product
@admin_router.callback_query(F.data == "admin_prod_edit_list")
async def admin_edit_product_list(callback: CallbackQuery):
    builder = InlineKeyboardBuilder()
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT id, name, price FROM products") as cursor:
            prods = await cursor.fetchall()

    if not prods:
        await callback.answer("هیچ محصولی برای ویرایش وجود ندارد!", show_alert=True)
        return

    for p_id, name, price in prods:
        builder.button(text=f"🔵 {name} ({price:,} ت)", callback_data=f"editprod_{p_id}")
    builder.button(text="🔙 بازگشت", callback_data="admin_prod_menu")
    builder.adjust(1)
    await callback.message.edit_text("کدام محصول را می‌خواهید ویرایش کنید؟", reply_markup=builder.as_markup())
    await callback.answer()


@admin_router.callback_query(F.data.startswith("editprod_"))
async def admin_edit_product_menu(callback: CallbackQuery, state: FSMContext):
    p_id = callback.data.split('_')[1]
    await state.update_data(edit_prod_id=p_id)

    builder = InlineKeyboardBuilder()
    builder.button(text="📝 نام", callback_data="editfield_name")
    builder.button(text="📋 مشخصات", callback_data="editfield_features")
    builder.button(text="🎨 دکمه‌های سایز/رنگ", callback_data="editfield_options")
    builder.button(text="💰 قیمت", callback_data="editfield_price")
    builder.button(text="🖼 عکس‌ها", callback_data="editfield_photos")
    builder.button(text="🔙 بازگشت به لیست", callback_data="admin_prod_edit_list")
    builder.adjust(2, 2, 1, 1)

    await callback.message.edit_text("کدام بخش از این محصول را می‌خواهید تغییر دهید؟", reply_markup=builder.as_markup())
    await callback.answer()


@admin_router.callback_query(F.data.startswith("editfield_"))
async def admin_edit_field_prompt(callback: CallbackQuery, state: FSMContext):
    field = callback.data.split('_')[1]
    await state.update_data(edit_field=field)
    await callback.message.delete()

    if field == "photos":
        await state.update_data(new_photos=[])
        await callback.message.answer(
            "🖼 عکس‌های جدید را یکی‌یکی بفرستید و در پایان روی «✅ اتمام و ذخیره نهایی» بزنید:",
            reply_markup=photo_upload_keyboard()
        )
        await state.set_state(AdminState.waiting_for_edit_prod_photos)
    else:
        prompts = {
            "name": "📝 نام جدید محصول را ارسال کنید:",
            "features": "📋 توضیحات و مشخصات جدید را ارسال کنید:",
            "options": "🎨 گزینه‌های جدید انتخاب (جدا شده با کاما) را ارسال کنید:\nمثال: <code>سایز L, سایز XL</code>",
            "price": "💰 قیمت جدید را به عدد (تومان) ارسال کنید:"
        }
        await callback.message.answer(prompts[field], reply_markup=cancel_keyboard())
        await state.set_state(AdminState.waiting_for_edit_prod_value)
    await callback.answer()


@admin_router.message(AdminState.waiting_for_edit_prod_value, F.text)
async def admin_save_edited_field(msg: Message, state: FSMContext):
    data = await state.get_data()
    field = data['edit_field']
    p_id = data['edit_prod_id']
    val = msg.text.strip()

    if field == "price":
        clean_price = to_english_digits(val).replace(",", "")
        if not clean_price.isdigit():
            await msg.answer("❌ لطفا قیمت را فقط به صورت عدد وارد کنید:")
            return
        val = int(clean_price)
    elif field == "options":
        val = html.escape(val.replace("،", ","))
    else:
        val = html.escape(val)

    if msg.from_user.id != ADMIN_ID:
        await state.clear()
        await msg.answer(
            "🔵 <b>ویرایش محصول با موفقیت شبیه‌سازی شد!</b>\n"
            "<i>در ربات اختصاصی فروشگاه شما، تغییرات بلافاصله اعمال می‌شوند.</i>",
            reply_markup=admin_main_keyboard()
        )
        return

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(f"UPDATE products SET {field} = ? WHERE id = ?", (val, p_id))
        await db.commit()

    await state.clear()
    await msg.answer("✅ محصول با موفقیت بروزرسانی شد!", reply_markup=admin_main_keyboard())


@admin_router.message(AdminState.waiting_for_edit_prod_photos, F.photo)
async def admin_collect_edited_photos(msg: Message, state: FSMContext):
    data = await state.get_data()
    photos = data.get("new_photos", [])
    if len(photos) >= 10:
        await msg.answer("⚠️ حداکثر ۱۰ عکس مجاز است!")
        return
    photos.append(msg.photo[-1].file_id)
    await state.update_data(new_photos=photos)
    await msg.answer(f"📸 عکس <b>{len(photos)}</b> دریافت شد! عکس بعدی را بفرستید یا روی «✅ اتمام و ذخیره نهایی» بزنید.")


@admin_router.message(AdminState.waiting_for_edit_prod_photos, F.text == "✅ اتمام و ذخیره نهایی")
async def admin_save_edited_photos(msg: Message, state: FSMContext):
    data = await state.get_data()

    if msg.from_user.id != ADMIN_ID:
        await state.clear()
        await msg.answer(
            "🔵 <b>بروزرسانی تصاویر با موفقیت شبیه‌سازی شد!</b>\n"
            "<i>در ربات اختصاصی فروشگاه شما، گالری جدید بلافاصله جایگزین می‌شود.</i>",
            reply_markup=admin_main_keyboard()
        )
        return

    photos_json = json.dumps(data.get("new_photos", []))
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE products SET photos = ? WHERE id = ?", (photos_json, data['edit_prod_id']))
        await db.commit()
    await state.clear()
    await msg.answer("✅ تصاویر محصول با موفقیت بروزرسانی شد!", reply_markup=admin_main_keyboard())


# 4. Delete Product
@admin_router.callback_query(F.data == "admin_prod_del_list")
async def admin_del_product_list(callback: CallbackQuery):
    builder = InlineKeyboardBuilder()
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT id, name FROM products") as cursor:
            prods = await cursor.fetchall()

    if not prods:
        await callback.answer("هیچ محصولی وجود ندارد!", show_alert=True)
        return

    for p_id, name in prods:
        builder.button(text=f"🔴 حذف: {name}", callback_data=f"delprod_{p_id}")
    builder.button(text="🔙 بازگشت", callback_data="admin_prod_menu")
    builder.adjust(1)
    await callback.message.edit_text("کدام محصول از فروشگاه حذف شود؟", reply_markup=builder.as_markup())
    await callback.answer()


@admin_router.callback_query(F.data.startswith("delprod_"))
async def admin_delete_execute(callback: CallbackQuery):
    p_id = callback.data.split('_')[1]
    text, markup = await render_product_admin_menu()

    if callback.from_user.id != ADMIN_ID:
        await callback.message.edit_text(
            "🧪 <b>[شبیه‌سازی دمو]</b> دستور حذف محصول اجرا شد (در نسخه دمو محصولات نمونه محافظت می‌شوند).\n\n" + text,
            reply_markup=markup
        )
        await callback.answer("شبیه‌سازی حذف انجام شد!")
        return

    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM cart WHERE product_id = ?", (p_id,))
        await db.execute("DELETE FROM products WHERE id = ?", (p_id,))
        await db.commit()
    await callback.message.edit_text("✅ محصول با موفقیت حذف شد.\n\n" + text, reply_markup=markup)
    await callback.answer()


# ==========================================
# ✅ ORDER APPROVAL, REJECTION & TRACKING CODE
# ==========================================
@admin_router.callback_query(F.data.startswith("order_approve_"))
async def approve_order(callback: CallbackQuery, bot: Bot):
    customer_id = int(callback.data.split('_')[2])
    if callback.from_user.id != ADMIN_ID and callback.from_user.id != customer_id:
        await callback.answer("⛔️ دسترسی غیرمجاز!", show_alert=True)
        return

    try:
        await bot.send_message(
            chat_id=customer_id,
            text=(
                "🎉 <b>فیش واریزی شما توسط مدیریت تایید شد!</b>\n"
                "<blockquote>سفارش شما در حال آماده‌سازی و بسته‌بندی است. به محض تحویل به پست، کد رهگیری برایتان ارسال خواهد شد. 📦</blockquote>"
            )
        )
    except Exception:
        pass

    builder = InlineKeyboardBuilder()
    builder.button(text="📮 ارسال کد رهگیری پستی به مشتری", callback_data=f"order_track_{customer_id}")
    builder.button(text="💬 چت مستقیم با مشتری", url=f"tg://user?id={customer_id}")
    builder.adjust(1)

    base_html = callback.message.html_text
    new_html = base_html + "\n\n🟢 <b>وضعیت: فیش تایید شد (در انتظار ارسال کد رهگیری)</b>"

    if callback.message.photo:
        await callback.message.edit_caption(caption=new_html, reply_markup=builder.as_markup())
    else:
        await callback.message.edit_text(text=new_html, reply_markup=builder.as_markup())
    await callback.answer("✅ سفارش تایید شد و به مشتری اطلاع داده شد!")


@admin_router.callback_query(F.data.startswith("order_reject_"))
async def reject_order(callback: CallbackQuery, bot: Bot):
    customer_id = int(callback.data.split('_')[2])
    if callback.from_user.id != ADMIN_ID and callback.from_user.id != customer_id:
        await callback.answer("⛔️ دسترسی غیرمجاز!", show_alert=True)
        return

    try:
        await bot.send_message(
            chat_id=customer_id,
            text=(
                "⚠️ <b>اطلاعیه در خصوص سفارش شما</b>\n"
                "<blockquote>متاسفانه فیش واریزی یا اطلاعات ارسالی شما مورد تایید قرار نگرفت.\n"
                "لطفا جهت بررسی با بخش 📞 پشتیبانی در ارتباط باشید.</blockquote>"
            )
        )
    except Exception:
        pass

    builder = InlineKeyboardBuilder()
    builder.button(text="💬 چت مستقیم با مشتری", url=f"tg://user?id={customer_id}")

    base_html = callback.message.html_text
    new_html = base_html + "\n\n🔴 <b>وضعیت: رد شده</b>"

    if callback.message.photo:
        await callback.message.edit_caption(caption=new_html, reply_markup=builder.as_markup())
    else:
        await callback.message.edit_text(text=new_html, reply_markup=builder.as_markup())
    await callback.answer("❌ سفارش رد شد و به مشتری اطلاع داده شد.")


@admin_router.callback_query(F.data.startswith("order_track_"))
async def prompt_tracking_code(callback: CallbackQuery, state: FSMContext):
    customer_id = int(callback.data.split('_')[2])
    if callback.from_user.id != ADMIN_ID and callback.from_user.id != customer_id:
        await callback.answer("⛔️ دسترسی غیرمجاز!", show_alert=True)
        return

    await state.update_data(track_customer_id=customer_id)
    await callback.message.answer(
        "📮 <b>کد رهگیری مرسوله (پست یا تیپاکس)</b> را تایپ کرده و بفرستید تا همراه با لینک پیگیری برای مشتری ارسال شود:",
        reply_markup=cancel_keyboard()
    )
    await state.set_state(AdminState.waiting_for_tracking_code)
    await callback.answer()


@admin_router.message(AdminState.waiting_for_tracking_code, F.text)
async def send_tracking_code(msg: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    customer_id = data['track_customer_id']
    code = html.escape(to_english_digits(msg.text.strip()))

    track_builder = InlineKeyboardBuilder()
    track_builder.button(text="🌐 ورود به سامانه رهگیری پست", url="https://tracking.post.ir/")

    try:
        await bot.send_message(
            chat_id=customer_id,
            text=(
                "📦 <b>سفارش شما تحویل پست گردید!</b> 🎉\n"
                f"<blockquote>📮 <b>کد رهگیری مرسوله:</b> <code>{code}</code>\n"
                "<i>(با ضربه روی کد، خودکار کپی می‌شود)</i></blockquote>\n"
                "از طریق دکمه زیر می‌توانید وضعیت لحظه‌ای بسته خود را مشاهده کنید:"
            ),
            reply_markup=track_builder.as_markup()
        )
    except Exception:
        pass

    await state.clear()
    await msg.answer("✅ کد رهگیری با موفقیت برای مشتری ارسال شد!", reply_markup=admin_main_keyboard())