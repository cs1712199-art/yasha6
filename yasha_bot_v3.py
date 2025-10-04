import logging, sqlite3, re, os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

logging.basicConfig(level=logging.INFO)
DB_PATH = "yasha.db"

def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS accounts (
            chat_id INTEGER,
            currency TEXT,
            precision INTEGER DEFAULT 2,
            balance REAL DEFAULT 0,
            PRIMARY KEY (chat_id, currency)
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER,
            currency TEXT,
            amount REAL,
            comment TEXT
        )""")

def format_number(value, decimals=2):
    return f"{value:,.{decimals}f}".replace(",", "'")

async def add_currency(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if len(context.args) == 0:
        await update.message.reply_text("Usage: /add [currency] [precision(optional)]")
        return
    currency = context.args[0].lower()
    precision = int(context.args[1]) if len(context.args) > 1 else 2
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("INSERT OR IGNORE INTO accounts (chat_id, currency, precision, balance) VALUES (?, ?, ?, 0)", (chat_id, currency, precision))
    await update.message.reply_text(f"The account was added. The accuracy of {precision} digits after the decimal point is established.")

async def delete_currency(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    if len(context.args) == 0:
        await update.message.reply_text("Usage: /delete [currency]")
        return
    currency = context.args[0].lower()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM accounts WHERE chat_id=? AND currency=?", (chat_id, currency))
        conn.execute("DELETE FROM history WHERE chat_id=? AND currency=?", (chat_id, currency))
    await update.message.reply_text("The account was deleted.")

async def handle_transaction(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    text = update.message.text.strip().lstrip("/")
    parts = text.split(" ", 2)
    if len(parts) < 2:
        return
    currency = parts[0].lower()
    expr = parts[1]
    comment = parts[2] if len(parts) > 2 else ""
    try:
        amount = eval(expr)
    except Exception:
        await update.message.reply_text("Invalid expression.")
        return

    with sqlite3.connect(DB_PATH) as conn:
        c = conn.cursor()
        c.execute("SELECT precision, balance FROM accounts WHERE chat_id=? AND currency=?", (chat_id, currency))
        row = c.fetchone()
        if not row:
            await update.message.reply_text(f"Account '{currency}' not found. Add it using /add {currency}")
            return
        precision, balance = row
        new_balance = balance + amount
        c.execute("UPDATE accounts SET balance=? WHERE chat_id=? AND currency=?", (new_balance, chat_id, currency))
        c.execute("INSERT INTO history (chat_id, currency, amount, comment) VALUES (?, ?, ?, ?)", (chat_id, currency, amount, comment))
        conn.commit()

    keyboard = [[InlineKeyboardButton("Discard changes", callback_data=f"discard|{currency}|{amount}")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    sign = "+" if amount >= 0 else ""
    await update.message.reply_text(f"Remember. {sign}{format_number(amount, precision)}\nBalance: {format_number(new_balance, precision)} {currency}", reply_markup=reply_markup)

async def discard_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    chat_id = query.message.chat_id
    _, currency, amount_str = query.data.split("|")
    amount = float(amount_str)
    with sqlite3.connect(DB_PATH) as conn:
        c = conn.cursor()
        c.execute("SELECT precision, balance FROM accounts WHERE chat_id=? AND currency=?", (chat_id, currency))
        row = c.fetchone()
        if not row:
            await query.edit_message_text("Account not found.")
            return
        precision, balance = row
        new_balance = balance - amount
        c.execute("UPDATE accounts SET balance=? WHERE chat_id=? AND currency=?", (new_balance, chat_id, currency))
        c.execute("DELETE FROM history WHERE chat_id=? AND currency=? ORDER BY id DESC LIMIT 1", (chat_id, currency))
        conn.commit()
    await query.edit_message_text(f"Changes discarded. Balance: {format_number(new_balance, precision)} {currency}")

async def give(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute("SELECT currency, precision, balance FROM accounts WHERE chat_id=?", (chat_id,)).fetchall()
    if not rows:
        await update.message.reply_text("No accounts found.")
        return
    text = "Of your funds:\n" + "\n".join([f"{format_number(b, p)} {c}" for c, p, b in rows])
    await update.message.reply_text(text)

async def verified(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM history WHERE chat_id=?", (chat_id,))
    await update.message.reply_text("Yasha, verified")

def main():
    init_db()
    token = os.getenv("TELEGRAM_TOKEN")
    app = ApplicationBuilder().token(token).build()
    app.add_handler(CommandHandler("add", add_currency))
    app.add_handler(CommandHandler("delete", delete_currency))
    app.add_handler(CommandHandler("give", give))
    app.add_handler(CommandHandler("verified", verified))
    app.add_handler(CallbackQueryHandler(discard_callback))
    app.add_handler(MessageHandler(filters.COMMAND, handle_transaction))
    app.run_polling()

if __name__ == "__main__":
    main()
