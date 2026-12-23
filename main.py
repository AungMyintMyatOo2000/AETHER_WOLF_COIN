
import os
import time
import sqlite3
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton, WebAppInfo

# =========================
# AETHER WOLF COIN (AWC)
# =========================

TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

if not TOKEN:
    raise SystemExit("BOT_TOKEN မရှိပါ။ Token သတ်မှတ်ပေးပါ။")

bot = telebot.TeleBot(TOKEN, parse_mode="HTML")
DB = "awc_database.db"
WEBAPP_URL = "https://aungmyintmyatoo2000.github.io/AETHER_WOLF_COIN/"

COIN_NAME = "AETHER WOLF COIN"
SYMBOL = "AWC"

MINING_REWARD = 10
DAILY_REWARD = 5
REFERRAL_REWARD = 50
MINING_COOLDOWN = 24 * 60 * 60

# =========================
# DATABASE
# =========================

def connect():
    return sqlite3.connect(DB, timeout=30)

def setup_database():
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                balance REAL DEFAULT 0,
                last_mining INTEGER DEFAULT 0,
                last_daily INTEGER DEFAULT 0,
                referrals INTEGER DEFAULT 0,
                referred_by INTEGER DEFAULT 0
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                name TEXT PRIMARY KEY,
                value TEXT
            )
        """)

        db.execute("""
            INSERT OR IGNORE INTO settings VALUES
            ('mining_enabled', '1')
        """)

        db.execute("""
            INSERT OR IGNORE INTO settings VALUES
            ('withdraw_enabled', '0')
        """)

def setting(name):
    with connect() as db:
        row = db.execute(
            "SELECT value FROM settings WHERE name=?",
            (name,)
        ).fetchone()
        return row[0] if row else "0"

def set_setting(name, value):
    with connect() as db:
        db.execute("""
            INSERT OR REPLACE INTO settings VALUES (?,?)
        """, (name, str(value)))

def get_user(user_id):
    with connect() as db:
        return db.execute(
            "SELECT * FROM users WHERE user_id=?",
            (user_id,)
        ).fetchone()

def add_user(user_id, username):
    with connect() as db:
        db.execute("""
            INSERT OR IGNORE INTO users
            (user_id, username)
            VALUES (?,?)
        """, (user_id, username or ""))

def add_balance(user_id, amount):
    with connect() as db:
        db.execute("""
            UPDATE users
            SET balance = balance + ?
            WHERE user_id=?
        """, (amount, user_id))

# =========================
# KEYBOARD
# =========================

def main_menu():
    kb = InlineKeyboardMarkup(row_width=2)

    kb.add(
        InlineKeyboardButton("⛏️ MINING", callback_data="mine"),
        InlineKeyboardButton("💰 BALANCE", callback_data="balance")
    )

    kb.add(
        InlineKeyboardButton("🎁 DAILY BONUS", callback_data="daily"),
        InlineKeyboardButton("👥 REFERRAL", callback_data="referral")
    )

    kb.add(
        InlineKeyboardButton("🏆 LEADERBOARD", callback_data="leaderboard"),
        InlineKeyboardButton("💸 WITHDRAW", callback_data="withdraw")
    )

    kb.add(
        InlineKeyboardButton("ℹ️ HELP", callback_data="help")
    )

    return kb

# =========================
# START
# =========================

def webapp_menu():
    kb = ReplyKeyboardMarkup(resize_keyboard=True)
    kb.add(KeyboardButton("🚀 OPEN BOT", web_app=WebAppInfo(url=WEBAPP_URL)))
    return kb


@bot.message_handler(commands=["start"])
def start(message):
    uid = message.from_user.id
    username = message.from_user.username or ""

    existed = get_user(uid)

    if not existed:
        add_user(uid, username)

        parts = message.text.split(maxsplit=1)

        if len(parts) == 2 and parts[1].isdigit():
            referrer = int(parts[1])

            if referrer != uid and get_user(referrer):
                with connect() as db:
                    db.execute("""
                        UPDATE users
                        SET balance=balance+?,
                            referrals=referrals+1
                        WHERE user_id=?
                    """, (REFERRAL_REWARD, referrer))

                    db.execute("""
                        UPDATE users
                        SET referred_by=?
                        WHERE user_id=?
                    """, (referrer, uid))

                try:
                    bot.send_message(
                        referrer,
                        f"🎉 Referral အသစ်ရရှိပါပြီ။ +{REFERRAL_REWARD} AWC"
                    )
                except Exception:
                    pass

    text = (
        f"🐺 <b>WELCOME TO {COIN_NAME}</b>\n\n"
        f"💎 Coin: <b>{SYMBOL}</b>\n"
        f"⛏️ Manual Mining: {MINING_REWARD} AWC\n"
        f"🎁 Daily Bonus: {DAILY_REWARD} AWC\n\n"
        "သင့်ရဲ့ AWC Mining ခရီးစဉ်ကို စတင်လိုက်ပါ။"
    )

    bot.send_message(
        message.chat.id,
        "🚀 AWC Mini App ကို ဖွင့်ရန် OPEN BOT ကို နှိပ်ပါ။",
        reply_markup=webapp_menu()
    )

    bot.send_message(
        message.chat.id,
        text,
        reply_markup=main_menu()
    )

# =========================
# CALLBACKS
# =========================

@bot.callback_query_handler(func=lambda call: True)
def callback(call):
    uid = call.from_user.id
    data = call.data

    user = get_user(uid)

    if not user:
        bot.answer_callback_query(
            call.id,
            "အရင်ဆုံး /start လုပ်ပေးပါ။"
        )
        return

    if data == "mine":
        if setting("mining_enabled") != "1":
            bot.answer_callback_query(
                call.id, "Mining ယာယီပိတ်ထားပါတယ်။"
            )
            return

        now = int(time.time())
        last = user[3]

        if now - last < MINING_COOLDOWN:
            remaining = MINING_COOLDOWN - (now - last)
            hours = remaining // 3600
            minutes = (remaining % 3600) // 60

            bot.answer_callback_query(
                call.id,
                f"နောက်ထပ် Mining လုပ်ရန် {hours} နာရီ {minutes} မိနစ် စောင့်ပါ။",
                show_alert=True
            )
            return

        with connect() as db:
            db.execute("""
                UPDATE users
                SET balance=balance+?,
                    last_mining=?
                WHERE user_id=?
            """, (MINING_REWARD, now, uid))

        bot.answer_callback_query(
            call.id,
            f"+{MINING_REWARD} AWC ရရှိပါပြီ!"
        )

        bot.send_message(
            call.message.chat.id,
            f"⛏️ <b>MINING SUCCESS!</b>\n\n"
            f"🐺 +{MINING_REWARD} AWC ရရှိပါပြီ။"
        )

    elif data == "balance":
        user = get_user(uid)

        bot.answer_callback_query(call.id)

        bot.send_message(
            call.message.chat.id,
            f"💰 <b>YOUR AWC BALANCE</b>\n\n"
            f"🐺 Coin: <b>{user[2]:,.2f} AWC</b>\n"
            f"👥 Referrals: <b>{user[5]}</b>"
        )

    elif data == "daily":
        now = int(time.time())
        last = user[4]

        if now - last < 86400:
            bot.answer_callback_query(
                call.id,
                "မနက်ဖြန်မှ Daily Bonus ပြန်ယူနိုင်ပါမယ်။",
                show_alert=True
            )
            return

        with connect() as db:
            db.execute("""
                UPDATE users
                SET balance=balance+?,
                    last_daily=?
                WHERE user_id=?
            """, (DAILY_REWARD, now, uid))

        bot.answer_callback_query(
            call.id,
            f"+{DAILY_REWARD} AWC ရရှိပါပြီ!"
        )

        bot.send_message(
            call.message.chat.id,
            f"🎁 Daily Bonus +{DAILY_REWARD} AWC ရရှိပါပြီ။"
        )

    elif data == "referral":
        me = bot.get_me()
        link = f"https://t.me/{me.username}?start={uid}"

        bot.answer_callback_query(call.id)

        bot.send_message(
            call.message.chat.id,
            "👥 <b>INVITE FRIENDS</b>\n\n"
            f"🎁 သူငယ်ချင်းတစ်ယောက်အတွက် "
            f"{REFERRAL_REWARD} AWC ရရှိမယ်။\n\n"
            f"🔗 Your Link:\n<code>{link}</code>"
        )

    elif data == "leaderboard":
        with connect() as db:
            rows = db.execute("""
                SELECT username, balance
                FROM users
                ORDER BY balance DESC
                LIMIT 10
            """).fetchall()

        text = "🏆 <b>AWC LEADERBOARD</b>\n\n"

        for i, row in enumerate(rows, 1):
            name = row[0] or "User"
            text += f"{i}. {name} — {row[1]:,.2f} AWC\n"

        bot.answer_callback_query(call.id)
        bot.send_message(call.message.chat.id, text)

    elif data == "withdraw":
        bot.answer_callback_query(call.id)

        bot.send_message(
            call.message.chat.id,
            "💸 <b>WITHDRAW TEMPORARILY CLOSED</b>\n\n"
            "AWC Withdraw ကို ယာယီပိတ်ထားပါတယ်။\n"
            "သင့် Coin Balance ကို ဆက်လက်သိမ်းဆည်းထားပါတယ်။"
        )

    elif data == "help":
        bot.answer_callback_query(call.id)

        bot.send_message(
            call.message.chat.id,
            "ℹ️ <b>AWC HELP</b>\n\n"
            "/start - Start Bot\n"
            "/balance - Check Balance\n"
            "/admin - Admin Panel"
        )

# =========================
# USER COMMANDS
# =========================

@bot.message_handler(commands=["balance"])
def balance(message):
    user = get_user(message.from_user.id)

    if not user:
        bot.reply_to(message, "အရင်ဆုံး /start လုပ်ပါ။")
        return

    bot.reply_to(
        message,
        f"💰 Balance: <b>{user[2]:,.2f} AWC</b>"
    )

# =========================
# ADMIN PANEL
# =========================

@bot.message_handler(commands=["admin"])
def admin(message):
    if message.from_user.id != ADMIN_ID or ADMIN_ID == 0:
        bot.reply_to(message, "⛔ Admin Only!")
        return

    kb = InlineKeyboardMarkup(row_width=2)

    kb.add(
        InlineKeyboardButton(
            "▶️ Mining ON",
            callback_data="admin_mining_on"
        ),
        InlineKeyboardButton(
            "⏸️ Mining OFF",
            callback_data="admin_mining_off"
        )
    )

    kb.add(
        InlineKeyboardButton(
            "📊 Statistics",
            callback_data="admin_stats"
        ),
        InlineKeyboardButton(
            "💸 Withdraw Status",
            callback_data="admin_withdraw"
        )
    )

    bot.send_message(
        message.chat.id,
        "👨‍💻 <b>AWC ADMIN PANEL</b>",
        reply_markup=kb
    )

@bot.callback_query_handler(
    func=lambda call: call.data.startswith("admin_")
)
def admin_callbacks(call):
    if call.from_user.id != ADMIN_ID or ADMIN_ID == 0:
        bot.answer_callback_query(call.id, "Admin Only!")
        return

    data = call.data

    if data == "admin_mining_on":
        set_setting("mining_enabled", "1")
        result = "Mining ဖွင့်ပြီးပါပြီ။"

    elif data == "admin_mining_off":
        set_setting("mining_enabled", "0")
        result = "Mining ပိတ်ပြီးပါပြီ။"

    elif data == "admin_stats":
        with connect() as db:
            total = db.execute(
                "SELECT COUNT(*) FROM users"
            ).fetchone()[0]

            supply = db.execute(
                "SELECT SUM(balance) FROM users"
            ).fetchone()[0] or 0

        result = (
            f"📊 AWC STATISTICS\n\n"
            f"👥 Users: {total}\n"
            f"💰 Total Balance: {supply:,.2f} AWC"
        )

    elif data == "admin_withdraw":
        result = "Withdraw: TEMPORARILY CLOSED"

    else:
        result = "Unknown command"

    bot.answer_callback_query(call.id, result, show_alert=True)

# =========================
# ADMIN ADD COIN
# =========================

@bot.message_handler(commands=["addcoin"])
def addcoin(message):
    if message.from_user.id != ADMIN_ID or ADMIN_ID == 0:
        bot.reply_to(message, "⛔ Admin Only!")
        return

    parts = message.text.split()

    if len(parts) != 3:
        bot.reply_to(
            message,
            "အသုံးပြုပုံ:\n/addcoin USER_ID AMOUNT"
        )
        return

    try:
        target = int(parts[1])
        amount = float(parts[2])

        if amount <= 0 or not get_user(target):
            raise ValueError

        add_balance(target, amount)

        bot.reply_to(
            message,
            f"✅ {amount:g} AWC ထည့်ပေးပြီးပါပြီ။"
        )

        bot.send_message(
            target,
            f"🎁 Admin မှ {amount:g} AWC ရရှိပါပြီ။"
        )

    except ValueError:
        bot.reply_to(message, "User ID သို့မဟုတ် Amount မှားနေပါတယ်။")

# =========================
# START BOT
# =========================

setup_database()

print("🐺 AETHER WOLF COIN BOT STARTING...")
print("💎 Coin: AWC")
print("⛏️ Mining: MANUAL")
print("💸 Withdraw: TEMPORARILY CLOSED")

bot.infinity_polling(
    skip_pending=True,
    timeout=30,
    long_polling_timeout=30
)
