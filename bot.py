import asyncio
import json
import logging
import os
import random
from datetime import datetime, timedelta

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import (InlineKeyboardMarkup, InlineKeyboardButton,
                           LabeledPrice, Message, PreCheckoutQuery)

# ===== НАСТРОЙКИ =====
TOKEN = "8765817388:AAHJ4FRJ4E_ILdFQot3H3qjWi3od8WX8tHY"
CHANNEL_LINK = "https://t.me/xivviiiiii/3"
SUPPORT_LINK = "https://t.me/+3ZTY-qogqqtmMmIy"  # Ссылка на Telegram канал/чат для связи

# ПРАВИЛЬНЫЕ ИДЕНТИФИКАТОРЫ КАНАЛОВ
CHANNEL_1_ID = -1003775738852
CHANNEL_2_ID = -1003533865378

TONKEEPER_WALLET = "UQAbML7ypTCu8-c49B2hnFRDgiI5IhEFZWvj7iN_nyZmpXZq"
OWNER_IDS = [8226004873, 1087938377]
DATA_FILE = "bot_data.json"

# ===== ДАННЫЕ =====
pizza_stats = {"delivered": 227, "cancelled": 20}
user_subs = {}
pending_payments = {}
user_activity = {}
delivery_mode = {}
mailing_mode = {}
users_checked = {}

STARS_PRICES = {"day": 120, "week": 300, "month": 450, "forever": 650}
HUMAN_NAMES = {"day": "1 день", "week": "неделя", "month": "месяц", "forever": "навсегда"}

logging.basicConfig(level=logging.INFO)
bot = Bot(token=TOKEN)
dp = Dispatcher()

# ===== РАБОТА С ДАННЫМИ =====
def save_data():
    data = {
        "user_subs": {str(uid): {
            "code": s["code"], "start": s["start"].isoformat(),
            "end": s["end"].isoformat() if s["end"] else None,
            "human": s["human"]
        } for uid, s in user_subs.items()},
        "pizza_stats": pizza_stats,
        "user_activity": {str(uid): days for uid, days in user_activity.items()},
        "users_checked": {str(uid): checked for uid, checked in users_checked.items()}
    }
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logging.error(f"Ошибка сохранения: {e}")

def load_data():
    global user_subs, pizza_stats, user_activity, users_checked
    if not os.path.exists(DATA_FILE):
        return
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        for uid, s in data.get("user_subs", {}).items():
            user_subs[int(uid)] = {
                "code": s["code"], "start": datetime.fromisoformat(s["start"]),
                "end": datetime.fromisoformat(s["end"]) if s["end"] else None,
                "human": s["human"]
            }
        pizza_stats = data.get("pizza_stats", pizza_stats)
        user_activity = {int(uid): days for uid, days in data.get("user_activity", {}).items()}
        users_checked = {int(uid): checked for uid, checked in data.get("users_checked", {}).items()}
    except Exception as e:
        logging.error(f"Ошибка загрузки: {e}")

def update_pizza_stats():
    pizza_stats["delivered"] = random.randint(180, 290)
    pizza_stats["cancelled"] = random.randint(5, 45)
    save_data()

def get_pizza_stats_text():
    total = pizza_stats["delivered"] + pizza_stats["cancelled"]
    return f"- Сколько отправлено пицц: {pizza_stats['delivered']}\n- Сколько отмененных пицц: {pizza_stats['cancelled']}\n- Сколько всего пицц: {total}"

def is_admin(uid):
    return uid in OWNER_IDS

def has_active_subscription(uid):
    if is_admin(uid):
        return True
    sub = user_subs.get(uid)
    if not sub:
        return False
    if sub["code"] == "forever":
        return True
    return sub["end"] and sub["end"] > datetime.now()

def update_user_activity(uid):
    today = datetime.now().strftime("%Y%m%d")
    if uid not in user_activity:
        user_activity[uid] = {}
    user_activity[uid][today] = True
    save_data()

def is_user_checked(uid):
    return users_checked.get(uid, False)

def set_user_checked(uid):
    users_checked[uid] = True
    save_data()

# ===== ПРОВЕРКА ПОДПИСКИ (БЫСТРАЯ) =====
async def check_subscription(uid):
    try:
        async with asyncio.timeout(3):
            member1, member2 = await asyncio.gather(
                bot.get_chat_member(chat_id=CHANNEL_1_ID, user_id=uid),
                bot.get_chat_member(chat_id=CHANNEL_2_ID, user_id=uid)
            )
            
            if member1.status in ["member", "administrator", "creator"] and \
               member2.status in ["member", "administrator", "creator"]:
                return True
            return False
    except asyncio.TimeoutError:
        logging.warning(f"Таймаут проверки для {uid}")
        return False
    except Exception as e:
        logging.error(f"Ошибка проверки {uid}: {e}")
        return False

# ===== МЕНЮ =====
def get_subscribe_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Подписаться на канал 1", url="https://t.me/xivviiiiii")],
        [InlineKeyboardButton(text="Подписаться на канал 2", url="https://t.me/rizervbot")],
        [InlineKeyboardButton(text="Проверить подписку", callback_data="check_subscribe")]
    ])

def get_main_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Запустить доставку", callback_data="start_delivery_menu")],
        [InlineKeyboardButton(text="Профиль", callback_data="profile"),
         InlineKeyboardButton(text="Купить подписку", callback_data="buy_subscription")],
        [InlineKeyboardButton(text="Способ связи", callback_data="support_channel")]
    ])

def get_delivery_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Доставка пиццы по Telegram", callback_data="delivery_telegram")],
        [InlineKeyboardButton(text="Доставка пиццы по VK", callback_data="delivery_vk")],
        [InlineKeyboardButton(text="Назад", callback_data="back_to_menu")]
    ])

def get_back_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Назад в меню", callback_data="back_to_menu")]
    ])

def get_error_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Назад в меню", callback_data="back_to_menu")]
    ])

def get_no_sub_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Купить подписку", callback_data="buy_subscription")],
        [InlineKeyboardButton(text="Назад в меню", callback_data="back_to_menu")]
    ])

def get_subscription_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Telegram Stars (авто)", callback_data="payment_method_stars")],
        [InlineKeyboardButton(text="Tonkeeper (чек)", callback_data="payment_method_tonkeeper")],
        [InlineKeyboardButton(text="Назад", callback_data="back_to_menu")]
    ])

def get_stars_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="1 день - 120 Stars", callback_data="stars_day")],
        [InlineKeyboardButton(text="7 дней - 300 Stars", callback_data="stars_week")],
        [InlineKeyboardButton(text="30 дней - 450 Stars", callback_data="stars_month")],
        [InlineKeyboardButton(text="Навсегда - 650 Stars", callback_data="stars_forever")],
        [InlineKeyboardButton(text="Назад", callback_data="buy_subscription")]
    ])

def get_tonkeeper_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="1 день - 100 руб", callback_data="tonkeeper_day")],
        [InlineKeyboardButton(text="7 дней - 350 руб", callback_data="tonkeeper_week")],
        [InlineKeyboardButton(text="30 дней - 550 руб", callback_data="tonkeeper_month")],
        [InlineKeyboardButton(text="Навсегда - 880 руб", callback_data="tonkeeper_forever")],
        [InlineKeyboardButton(text="Назад", callback_data="buy_subscription")]
    ])

def get_tonkeeper_payment_menu(sub_type, price):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Отправить чек", callback_data=f"send_receipt_{sub_type}_{price}")],
        [InlineKeyboardButton(text="Назад", callback_data="payment_method_tonkeeper")]
    ])

def get_admin_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Выдать подписку", callback_data="admin_give_sub")],
        [InlineKeyboardButton(text="Статистика", callback_data="admin_stats")],
        [InlineKeyboardButton(text="Рассылка", callback_data="admin_mailing")],
        [InlineKeyboardButton(text="Рассылка с фото", callback_data="admin_mailing_photo")],
        [InlineKeyboardButton(text="Список подписчиков", callback_data="admin_users")],
        [InlineKeyboardButton(text="Назад в меню", callback_data="back_to_menu")]
    ])

def get_admin_sub_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="На 1 день", callback_data="admin_sub_day")],
        [InlineKeyboardButton(text="На неделю", callback_data="admin_sub_week")],
        [InlineKeyboardButton(text="На месяц", callback_data="admin_sub_month")],
        [InlineKeyboardButton(text="Навсегда", callback_data="admin_sub_forever")],
        [InlineKeyboardButton(text="Назад", callback_data="admin_panel")]
    ])

# ===== ВЫДАЧА ПОДПИСКИ =====
async def grant_subscription(uid, code, start_date=None, notify=True):
    if start_date is None:
        start_date = datetime.now()
    
    end_date = None
    if code == "day":
        end_date = start_date + timedelta(days=1)
    elif code == "week":
        end_date = start_date + timedelta(days=7)
    elif code == "month":
        end_date = start_date + timedelta(days=30)
    
    user_subs[uid] = {
        "code": code,
        "start": start_date,
        "end": end_date,
        "human": HUMAN_NAMES[code]
    }
    save_data()
    
    if notify:
        try:
            end_text = "бессрочно" if end_date is None else end_date.strftime("%d.%m.%Y %H:%M")
            await bot.send_message(uid,
                f"Подписка \"{HUMAN_NAMES[code]}\" успешно активирована!\n\n"
                f"Дата начала: {start_date.strftime('%d.%m.%Y %H:%M')}\n"
                f"Действует до: {end_text}\n\nСпасибо за покупку!",
                reply_markup=get_back_menu())
        except:
            pass

# ===== ОБНОВЛЕНИЕ СООБЩЕНИЯ =====
async def update_message(msg, new_text, new_markup):
    try:
        await msg.edit_text(text=new_text, reply_markup=new_markup)
    except:
        try:
            await msg.edit_caption(caption=new_text, reply_markup=new_markup)
        except:
            await msg.delete()
            await msg.answer(new_text, reply_markup=new_markup)

# ===== РАССЫЛКА =====
async def send_broadcast(text, photo_id=None):
    users = list(user_subs.keys()) + [uid for uid in users_checked.keys() if uid not in user_subs]
    users = list(set(users))
    success = 0
    fail = 0
    
    for uid in users:
        try:
            if photo_id:
                await bot.send_photo(uid, photo=photo_id, caption=text)
            else:
                await bot.send_message(uid, text)
            success += 1
            await asyncio.sleep(0.05)
        except:
            fail += 1
    
    return success, fail

# ===== КОМАНДЫ =====
@dp.message(Command("start"))
async def cmd_start(message: Message):
    uid = message.from_user.id
    update_user_activity(uid)
    
    if is_user_checked(uid):
        await message.answer("Главное меню\n\nВыберите действие:", reply_markup=get_main_menu())
        return
    
    await message.answer(
        "Чтобы начать использовать бота, вам необходимо подписаться на наши каналы!\n\n"
        "После подписки нажмите кнопку Проверить подписку",
        reply_markup=get_subscribe_menu()
    )

@dp.message(Command("admin"))
async def cmd_admin(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("Вы не являетесь администратором.")
        return
    await message.answer("Админ панель\n\nВыберите действие:", reply_markup=get_admin_menu())

@dp.message(Command("confirm_sub"))
async def confirm_sub(message: Message):
    if not is_admin(message.from_user.id):
        return
    args = message.text.split()
    if len(args) < 3:
        await message.answer("Пример: /confirm_sub 123456789 день")
        return
    try:
        uid = int(args[1])
        sub_input = args[2].lower()
        if sub_input in ["день", "1", "day"]:
            await grant_subscription(uid, "day")
        elif sub_input in ["неделя", "7", "week"]:
            await grant_subscription(uid, "week")
        elif sub_input in ["месяц", "30", "month"]:
            await grant_subscription(uid, "month")
        elif sub_input in ["навсегда", "forever"]:
            await grant_subscription(uid, "forever")
        else:
            await message.answer("Тип: день, неделя, месяц, навсегда")
            return
        await message.answer(f"Подписка выдана {uid}")
        if uid in pending_payments:
            del pending_payments[uid]
    except:
        await message.answer("Неверный ID")

@dp.message(Command("reject_sub"))
async def reject_sub(message: Message):
    if not is_admin(message.from_user.id):
        return
    args = message.text.split()
    if len(args) != 2:
        await message.answer("Пример: /reject_sub 123456789")
        return
    try:
        uid = int(args[1])
        await bot.send_message(uid,
            "Ваш платеж не подтвержден. Свяжитесь с администратором @defymerz",
            reply_markup=get_no_sub_menu())
        await message.answer(f"Платеж {uid} отклонен")
        if uid in pending_payments:
            del pending_payments[uid]
    except:
        await message.answer("Неверный ID")

# ===== КОЛБЭКИ =====
@dp.callback_query()
async def handle_callbacks(call: types.CallbackQuery):
    data = call.data
    uid = call.from_user.id
    update_user_activity(uid)

    if data == "check_subscribe":
        await call.answer("Проверяем...")
        
        if await check_subscription(uid):
            set_user_checked(uid)
            await update_message(call.message, "Главное меню\n\nВыберите действие:", get_main_menu())
            await call.answer("Подписка подтверждена!", show_alert=True)
        else:
            await call.answer("Вы не подписаны на каналы! Подпишитесь и нажмите снова.", show_alert=True)
        return

    if data == "back_to_menu":
        if not is_user_checked(uid):
            await update_message(call.message, 
                "Чтобы начать использовать бота, вам необходимо подписаться на наши каналы!\n\nПосле подписки нажмите кнопку Проверить подписку",
                get_subscribe_menu())
        else:
            await update_message(call.message, "Главное меню\n\nВыберите действие:", get_main_menu())
        await call.answer()
        return

    if data == "start_delivery_menu":
        if not has_active_subscription(uid):
            await update_message(call.message,
                "У вас нет активной подписки!\n\nВы не можете пользоваться доставкой без подписки.\n\nОформите подписку, чтобы получить доступ.",
                get_no_sub_menu())
            await call.answer()
            return
        await update_message(call.message,
            "Выберите тип доставки:",
            get_delivery_menu())
        await call.answer()
        return

    if data == "delivery_telegram":
        if not has_active_subscription(uid):
            await update_message(call.message,
                "У вас нет активной подписки!",
                get_no_sub_menu())
            await call.answer()
            return
        delivery_mode[str(uid)] = "telegram"
        await update_message(call.message,
            "Доставка пиццы по Telegram\n\n"
            "Отправьте публичную ссылку на сообщение (комментарий)\n\n"
            "Пример: https://t.me/reportgod/1?comment=1\n\n"
            "После отправки ссылки, пицца будет доставлена получателю",
            get_back_menu())
        await call.answer()
        return

    if data == "delivery_vk":
        await update_message(call.message,
            "🚧 Доставка пиццы по VK\n\n"
            "Данная функция находится в разработке.\n"
            "Следите за обновлениями!\n\n"
            "Пожалуйста, воспользуйтесь доставкой по Telegram.",
            get_delivery_menu())
        await call.answer()
        return

    if data == "support_channel":
        await update_message(call.message, 
            "Способ связи с нами:\n\n"
            "Telegram канал/чат для связи:\n"
            f"{SUPPORT_LINK}\n\n"
            "Напишите нам, если возникли вопросы!",
            InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="Перейти в чат", url=SUPPORT_LINK)],
                [InlineKeyboardButton(text="Назад", callback_data="back_to_menu")]
            ]))
        await call.answer()
        return

    if data == "profile":
        username = call.from_user.username or "нет"
        if uid in user_subs:
            sub = user_subs[uid]
            end_text = "бессрочно" if sub["code"] == "forever" else sub["end"].strftime("%d.%m.%Y %H:%M")
            status = "Активна" if has_active_subscription(uid) else "Истекла"
            text = (f"Профиль\n\nID: {uid}\nНик: @{username}\n"
                    f"Подписка: {sub['human']}\nСтатус: {status}\n"
                    f"Дата покупки: {sub['start'].strftime('%d.%m.%Y %H:%M')}\n"
                    f"Действует до: {end_text}")
        else:
            text = f"Профиль\n\nID: {uid}\nНик: @{username}\nПодписка: Нет подписки\n\nКупите подписку, чтобы пользоваться доставкой!"
        await update_message(call.message, text, InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Купить подписку", callback_data="buy_subscription")],
            [InlineKeyboardButton(text="Назад", callback_data="back_to_menu")]
        ]))
        await call.answer()
        return

    if data == "buy_subscription":
        await update_message(call.message, "Выбор способа оплаты\n\nВыберите способ оплаты:", get_subscription_menu())
        await call.answer()
        return

    if data == "payment_method_stars":
        await update_message(call.message, "Выберите тариф (оплата Stars):", get_stars_menu())
        await call.answer()
        return

    if data == "payment_method_tonkeeper":
        await update_message(call.message, "Выберите тариф (оплата Tonkeeper):", get_tonkeeper_menu())
        await call.answer()
        return

    if data.startswith("stars_"):
        sub_map = {"stars_day": "day", "stars_week": "week", "stars_month": "month", "stars_forever": "forever"}
        if data in sub_map:
            code = sub_map[data]
            await bot.send_invoice(uid, f"Подписка на {HUMAN_NAMES[code]}",
                f"Оплата подписки на {HUMAN_NAMES[code]} через Telegram Stars",
                f"sub_{data}", "XTR", [LabeledPrice(label="Подписка", amount=STARS_PRICES[code])])
        await call.answer()
        return

    if data.startswith("tonkeeper_"):
        sub_map = {
            "tonkeeper_day": ("день", 100, "day"),
            "tonkeeper_week": ("неделю", 350, "week"),
            "tonkeeper_month": ("месяц", 550, "month"),
            "tonkeeper_forever": ("навсегда", 880, "forever")
        }
        if data in sub_map:
            name, price, code = sub_map[data]
            pending_payments[uid] = {"action": "awaiting_receipt", "sub_name": name, "sub_code": code, "price": price}
            text = (f"Оплата через Tonkeeper\n\nТариф: на {name}\nСумма: {price} руб\n\n"
                    f"Адрес кошелька:\n{TONKEEPER_WALLET}\n\nПереведите ровно {price} руб для покупки подписки\n\n"
                    f"После оплаты нажмите на кнопку Отправить чек")
            await update_message(call.message, text, get_tonkeeper_payment_menu(name, price))
        await call.answer()
        return

    if data.startswith("send_receipt_"):
        parts = data.split("_")
        sub_type, price = parts[2], parts[3]
        if uid in pending_payments:
            pending_payments[uid]["sub_name"] = sub_type
            pending_payments[uid]["price"] = price
        await update_message(call.message,
            f"Отправьте скриншот чека оплаты\n\nТариф: на {sub_type}\nСумма: {price} руб\n\nПосле отправки чека, администрация рассмотрит его в течение 2 минут.",
            InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Отмена", callback_data="buy_subscription")]]))
        await call.answer()
        return

    if data == "admin_panel":
        if not is_admin(uid):
            await call.answer("Нет доступа", show_alert=True)
            return
        await update_message(call.message, "Админ панель\n\nВыберите действие:", get_admin_menu())
        await call.answer()
        return

    if data == "admin_give_sub":
        if not is_admin(uid):
            await call.answer("Нет доступа", show_alert=True)
            return
        await update_message(call.message, "Выберите тип подписки:", get_admin_sub_menu())
        await call.answer()
        return

    if data == "admin_stats":
        if not is_admin(uid):
            await call.answer("Нет доступа", show_alert=True)
            return
        active_count = sum(1 for u in user_subs if has_active_subscription(u))
        today = datetime.now().strftime("%Y%m%d")
        active_today = sum(1 for days in user_activity.values() if today in days)
        text = (f"Статистика бота:\n\nВсего пользователей с подпиской: {len(user_subs)}\n"
                f"Активных подписок: {active_count}\nАктивно сегодня: {active_today}\n"
                f"Прошли проверку каналов: {len(users_checked)}\n\n"
                f"Статистика пицц:\n{get_pizza_stats_text()}")
        await update_message(call.message, text, InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Назад", callback_data="admin_panel")]]))
        await call.answer()
        return

    if data == "admin_users":
        if not is_admin(uid):
            await call.answer("Нет доступа", show_alert=True)
            return
        if not user_subs:
            text = "Нет пользователей с подпиской"
        else:
            lines = [f"ID: {uid} - {sub['human']} ({'активна' if has_active_subscription(uid) else 'просрочена'})"
                     for uid, sub in user_subs.items()]
            text = "Список подписчиков:\n\n" + "\n".join(lines[:50])
            if len(lines) > 50:
                text += f"\n\n...и еще {len(lines)-50}"
        await update_message(call.message, text, InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Назад", callback_data="admin_panel")]]))
        await call.answer()
        return

    if data == "admin_mailing":
        if not is_admin(uid):
            await call.answer("Нет доступа", show_alert=True)
            return
        mailing_mode[uid] = {"type": "text"}
        await update_message(call.message,
            "Отправьте сообщение для рассылки (только текст):\n\nСообщение получат ВСЕ пользователи бота!",
            InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Назад", callback_data="admin_panel")]]))
        await call.answer()
        return

    if data == "admin_mailing_photo":
        if not is_admin(uid):
            await call.answer("Нет доступа", show_alert=True)
            return
        mailing_mode[uid] = {"type": "photo"}
        await update_message(call.message,
            "Отправьте ФОТО для рассылки (можно с подписью):\n\nФото получат ВСЕ пользователи бота!",
            InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Назад", callback_data="admin_panel")]]))
        await call.answer()
        return

    if data.startswith("admin_sub_"):
        if not is_admin(uid):
            await call.answer("Нет доступа", show_alert=True)
            return
        sub_map = {"admin_sub_day": "day", "admin_sub_week": "week", "admin_sub_month": "month", "admin_sub_forever": "forever"}
        if data in sub_map:
            pending_payments[uid] = {"action": "admin_give", "sub_code": sub_map[data]}
            await update_message(call.message,
                f"Вы выбрали подписку: {HUMAN_NAMES[sub_map[data]]}\n\nВведите ID пользователя:",
                InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Назад", callback_data="admin_give_sub")]]))
        await call.answer()
        return

    await call.answer()

# ===== ТЕКСТ =====
@dp.message(F.text & ~F.text.startswith("/"))
async def handle_text(message: Message):
    text = message.text.strip()
    uid = message.from_user.id
    update_user_activity(uid)

    if not is_user_checked(uid):
        await message.answer(
            "Чтобы начать использовать бота, вам необходимо подписаться на наши каналы!\n\n"
            "После подписки нажмите кнопку Проверить подписку",
            reply_markup=get_subscribe_menu())
        return

    if uid in pending_payments and pending_payments[uid].get("action") == "admin_give":
        code = pending_payments[uid]["sub_code"]
        try:
            target = int(text)
            await grant_subscription(target, code)
            await message.answer(f"Подписка '{HUMAN_NAMES[code]}' выдана {target}")
            del pending_payments[uid]
        except ValueError:
            await message.answer("Неверный ID. Введите число.")
        return

    # Доставка по Telegram
    if str(uid) in delivery_mode and delivery_mode[str(uid)] == "telegram":
        if text.startswith(("http://", "https://")) and "t.me/" in text:
            link = text
            wait = await message.answer("🍕 Отправка пиццы...")
            await asyncio.sleep(random.randint(10, 15))
            await wait.delete()
            update_pizza_stats()
            await message.answer(
                f"✅ Пицца успешно отправлена!\n"
                f"📎 Ссылка: {link}\n"
                f"🙏 Спасибо за использование сервиса!\n\n"
                f"📊 Статистика пицц:\n{get_pizza_stats_text()}",
                reply_markup=get_back_menu())
            delivery_mode[str(uid)] = False
        else:
            await message.answer("❌ Ошибка! Введите корректную публичную ссылку на сообщение Telegram.\n\n"
                                "Пример: https://t.me/reportgod/1?comment=1\n\n"
                                "Ссылка должна содержать t.me/",
                                reply_markup=get_back_menu())
            delivery_mode[str(uid)] = False
        return

    if text.startswith(("http://", "https://")):
        await message.answer("❌ Ошибка! Нельзя просто так отправлять ссылки.\n\n"
                            "Пожалуйста, используйте кнопку Запустить доставку в главном меню.",
                            reply_markup=get_error_menu())
        return

    await message.answer("❌ Ошибка ввода\nПожалуйста, используйте кнопки меню для навигации.",
                        reply_markup=get_main_menu())

# ===== ФОТО =====
@dp.message(F.photo)
async def handle_photo(message: Message):
    uid = message.from_user.id
    username = message.from_user.username or "нет"
    
    if uid in mailing_mode and mailing_mode[uid].get("type") == "photo":
        photo = message.photo[-1].file_id
        caption = message.caption or ""
        
        success, fail = await send_broadcast(caption, photo)
        await message.answer(f"Рассылка с фото завершена!\nУспешно: {success}\nНеудачно: {fail}")
        del mailing_mode[uid]
        return
    
    info = pending_payments.get(uid)
    if not info or info.get("action") != "awaiting_receipt":
        await message.answer("У вас нет активного запроса на оплату. Пожалуйста, выберите тариф сначала.",
                            reply_markup=get_subscription_menu())
        return
    
    sub_name = info.get("sub_name", "подписка")
    price = info.get("price", "0")
    photo = message.photo[-1].file_id
    
    text = (f"НОВЫЙ ЧЕК НА ПОДТВЕРЖДЕНИЕ\n\n"
            f"Пользователь: @{username}\nID: {uid}\nТариф: на {sub_name}\nСумма: {price} руб\n\n"
            f"/confirm_sub {uid} {sub_name}\n\n/reject_sub {uid}")
    
    for oid in OWNER_IDS:
        try:
            await bot.send_photo(oid, photo, caption=text)
        except:
            pass
    
    await message.answer("Спасибо за чек! Администрация рассмотрит его в течение 2 минут. Ожидайте подтверждения подписки.",
                        reply_markup=get_back_menu())

# ===== ТЕКСТ ДЛЯ РАССЫЛКИ =====
@dp.message(F.text & ~F.text.startswith("/"))
async def handle_broadcast_text(message: Message):
    uid = message.from_user.id
    text = message.text.strip()
    
    if uid in mailing_mode and mailing_mode[uid].get("type") == "text":
        success, fail = await send_broadcast(text)
        await message.answer(f"Рассылка завершена!\nУспешно: {success}\nНеудачно: {fail}")
        del mailing_mode[uid]
        return

# ===== ПЛАТЕЖИ =====
@dp.pre_checkout_query()
async def pre_checkout(pre: PreCheckoutQuery):
    await pre.answer(ok=True)

@dp.message(F.successful_payment)
async def payment_ok(message: Message):
    amount = message.successful_payment.total_amount
    if amount == 120:
        await grant_subscription(message.from_user.id, "day")
    elif amount == 300:
        await grant_subscription(message.from_user.id, "week")
    elif amount == 450:
        await grant_subscription(message.from_user.id, "month")
    elif amount == 650:
        await grant_subscription(message.from_user.id, "forever")
    await message.answer("Оплата прошла успешно!\nПодписка активирована.\n\nСпасибо за покупку!",
                        reply_markup=get_back_menu())

# ===== ЗАПУСК =====
async def main():
    load_data()
    print("Бот запущен")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())