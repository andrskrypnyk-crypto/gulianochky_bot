import os
import sqlite3
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
)

# --- DATABASE SETUP ---
def init_db():
    conn = sqlite3.connect("gulianochky.db")
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS hangouts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT,
            title TEXT,
            creator TEXT
        )
    """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS participants (
            hangout_id INTEGER,
            user_name TEXT,
            FOREIGN KEY(hangout_id) REFERENCES hangouts(id)
        )
    """
    )
    conn.commit()
    conn.close()

init_db()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    welcome_text = (
        "Привіт! 🍻 Я бот **Гуляночкі**.\n\n"
        "Допомагаю планувати, коли і хто йде гуляти!\n\n"
        "**Команди:**\n"
        "• `/add ДАТА | НАЗВА` — створити гулянку (напр., `/add 15.06 | Парк`)\n"
        "• `/list` — переглянути всі заплановані гулянки"
    )
    await update.message.reply_text(welcome_text, parse_mode="Markdown")

async def add_hangout(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = " ".join(context.args)
    if "|" not in text:
        await update.message.reply_text(
            "Неправильний формат! Використовуй: `/add Дата | Назва`\nПриклад: `/add 25.06 | Шашлики`",
            parse_mode="Markdown"
        )
        return

    date_part, title_part = map(str.strip, text.split("|", 1))
    user = update.effective_user
    user_name = user.first_name if user.first_name else "Анонім"

    conn = sqlite3.connect("gulianochky.db")
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO hangouts (date, title, creator) VALUES (?, ?, ?)",
        (date_part, title_part, user_name),
    )
    hangout_id = cursor.lastrowid
    conn.commit()
    conn.close()

    keyboard = [
        [InlineKeyboardButton("✅ Я йду!", callback_data=f"join_{hangout_id}")],
        [InlineKeyboardButton("❌ Я пас", callback_data=f"leave_{hangout_id}")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    msg = (
        f"🎉 **Нова гуляночка створена!**\n\n"
        f"📅 **Дата:** {date_part}\n"
        f"📍 **Подія:** {title_part}\n"
        f"👑 **Організатор:** {user_name}\n\n"
        f"Хто йде? Тисніть кнопку нижче 👇"
    )
    await update.message.reply_text(msg, reply_markup=reply_markup, parse_mode="Markdown")

async def list_hangouts(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = sqlite3.connect("gulianochky.db")
    cursor = conn.cursor()
    cursor.execute("SELECT id, date, title, creator FROM hangouts")
    rows = cursor.fetchall()
    conn.close()

    if not rows:
        await update.message.reply_text("Поки що немає запланованих гуляночок. Створи першу через /add!")
        return

    for row in rows:
        h_id, date, title, creator = row
        
        conn = sqlite3.connect("gulianochky.db")
        cursor = conn.cursor()
        cursor.execute("SELECT user_name FROM participants WHERE hangout_id = ?", (h_id,))
        participants = [p[0] for p in cursor.fetchall()]
        conn.close()

        participants_str = ", ".join(participants) if participants else "Щось ніхто ще не записався..."

        keyboard = [
            [InlineKeyboardButton("✅ Я йду!", callback_data=f"join_{h_id}")],
            [InlineKeyboardButton("❌ Я пас", callback_data=f"leave_{h_id}")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        msg = (
            f"📅 **Дата:** {date}\n"
            f"📍 **Подія:** {title}\n"
            f"👑 **Організатор:** {creator}\n"
            f"👥 **Учасники:** {participants_str}"
        )
        await update.message.reply_text(msg, reply_markup=reply_markup, parse_mode="Markdown")

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    data = query.data
    action, hangout_id_str = data.split("_")
    hangout_id = int(hangout_id_str)
    
    user = query.from_user
    user_name = user.first_name if user.first_name else "Анонім"

    conn = sqlite3.connect("gulianochky.db")
    cursor = conn.cursor()

    if action == "join":
        cursor.execute("SELECT * FROM participants WHERE hangout_id = ? AND user_name = ?", (hangout_id, user_name))
        if not cursor.fetchone():
            cursor.execute("INSERT INTO participants (hangout_id, user_name) VALUES (?, ?)", (hangout_id, user_name))
            conn.commit()
    elif action == "leave":
        cursor.execute("DELETE FROM participants WHERE hangout_id = ? AND user_name = ?", (hangout_id, user_name))
        conn.commit()

    cursor.execute("SELECT date, title, creator FROM hangouts WHERE id = ?", (hangout_id,))
    hangout = cursor.fetchone()

    cursor.execute("SELECT user_name FROM participants WHERE hangout_id = ?", (hangout_id,))
    participants = [p[0] for p in cursor.fetchall()]
    conn.close()

    if not hangout:
        await query.edit_message_text("Цю гуляночку вже видалено або її не існує.")
        return

    date, title, creator = hangout
    participants_str = ", ".join(participants) if participants else "Щось ніхто ще не записався..."

    keyboard = [
        [InlineKeyboardButton("✅ Я йду!", callback_data=f"join_{hangout_id}")],
        [InlineKeyboardButton("❌ Я пас", callback_data=f"leave_{hangout_id}")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    updated_msg = (
        f"📅 **Дата:** {date}\n"
        f"📍 **Подія:** {title}\n"
        f"👑 **Організатор:** {creator}\n"
        f"👥 **Учасники:** {participants_str}"
    )

    try:
        await query.edit_message_text(updated_msg, reply_markup=reply_markup, parse_mode="Markdown")
    except Exception:
        pass

def main():
    TOKEN = os.environ.get("BOT_TOKEN", "ТУТ_ТВІЙ_ТОКЕН")

    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("add", add_hangout))
    app.add_handler(CommandHandler("list", list_hangouts))
    app.add_handler(CallbackQueryHandler(button_handler))

    print("Бот 'Гуляночкі' запущено!")
    app.run_polling()

if __name__ == "__main__":
    main()
