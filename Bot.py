
import os
import sqlite3
import random
import time
import uuid
from datetime import date

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters
)

TOKEN = os.getenv("BOT_TOKEN")

db = sqlite3.connect("nevelet.db", check_same_thread=False)
db.execute("""
CREATE TABLE IF NOT EXISTS players (
    user_id INTEGER,
    chat_id INTEGER,
    name TEXT,
    coins INTEGER DEFAULT 1000,
    wins INTEGER DEFAULT 0,
    losses INTEGER DEFAULT 0,
    last_daily TEXT DEFAULT '',
    PRIMARY KEY(user_id, chat_id)
)
""")
db.commit()

pending = {}
duels = {}
mafia = {}

GENSHIN = [
    ("Кто является Архонтом Мондштадта?", "венти"),
    ("Как зовут главу Цисин в Ли Юэ?", "нин гуан"),
    ("Какой элемент у Дилюка?", "пиро"),
    ("Как зовут путешественницу из Инадзумы, связанную с комиссией Ясиро?", "аяка"),
    ("Как зовут дракона из Мондштадта?", "двалин"),
    ("Как называется регион Фонтейн?", "гидро"),
    ("Кто является Архонтом Сумеру?", "нахида"),
    ("Как зовут куклу-сёгуна Инадзумы?", "райден"),
    ("Как зовут лучницу из Мондштадта, владеющую Крио?", "диона"),
    ("Как зовут бывшего Предвестника, известного как Странник?", "странник"),
]

QUIZ = [
    ("Сколько будет 12 × 8?", "96"),
    ("Столица Франции?", "париж"),
    ("Сколько дней в високосном году?", "366"),
    ("Как называется самая большая планета Солнечной системы?", "юпитер"),
    ("Сколько сторон у шестиугольника?", "6"),
]

def player(user, chat):
    db.execute(
        "INSERT OR IGNORE INTO players(user_id,chat_id,name) VALUES(?,?,?)",
        (user.id, chat.id, user.first_name)
    )
    db.execute(
        "UPDATE players SET name=? WHERE user_id=? AND chat_id=?",
        (user.first_name, user.id, chat.id)
    )
    db.commit()

def balance(uid, cid):
    row = db.execute(
        "SELECT coins FROM players WHERE user_id=? AND chat_id=?",
        (uid, cid)
    ).fetchone()
    return row[0] if row else 0

def change(uid, cid, amount):
    db.execute(
        "UPDATE players SET coins=coins+? WHERE user_id=? AND chat_id=?",
        (amount, uid, cid)
    )
    db.commit()

def result(uid, cid, won):
    column = "wins" if won else "losses"
    db.execute(
        f"UPDATE players SET {column}={column}+1 WHERE user_id=? AND chat_id=?",
        (uid, cid)
    )
    db.commit()

def clean(text):
    return text.lower().strip().replace("ё", "е")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    player(update.effective_user, update.effective_chat)
    await update.message.reply_text(
        "✦ NEVELETGAME ✦\n\n"
        "Добро пожаловать в игровой клуб!\n\n"
        "/games — список игр\n"
        "/profile — твой профиль\n"
        "/balance — баланс\n"
        "/daily — ежедневная награда\n"
        "/help — помощь"
    )

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🎮 NEVELETGAME\n\n"
        "/games — игры\n"
        "/profile — профиль\n"
        "/balance — монеты\n"
        "/daily — ежедневный бонус\n"
        "/coin 100 — монетка\n"
        "/slots 100 — слоты\n"
        "/dice 100 — кубик\n"
        "/duel — вызвать на дуэль (ответом на сообщение)\n"
        "/genshin — вопрос по Genshin\n"
        "/quiz — викторина\n"
        "/guess — загадать число\n"
        "/answer число — ответить\n"
        "/mafia — создать комнату мафии\n"
        "/join — присоединиться к мафии\n"
        "/mafia_start — начать мафию\n"
        "/vote — голосовать (ответом на сообщение)\n"
        "/mafia_result — результат голосования\n"
        "/mafia_end — завершить игру"
    )

async def games(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🎮 ИГРЫ NEVELETGAME\n\n"
        "🕵️ Мафия — /mafia\n"
        "🎰 Казино — /coin, /slots, /dice\n"
        "⚔️ Дуэли — ответь на сообщение командой /duel\n"
        "🌌 Genshin — /genshin\n"
        "🧠 Викторина — /quiz\n"
        "🔢 Угадай число — /guess\n"
        "💎 Экономика — /daily, /balance"
    )

async def profile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u, c = update.effective_user, update.effective_chat
    player(u, c)
    row = db.execute(
        "SELECT coins,wins,losses FROM players WHERE user_id=? AND chat_id=?",
        (u.id, c.id)
    ).fetchone()
    await update.message.reply_text(
        f"👤 Профиль: {u.first_name}\n"
        f"💰 Монеты: {row[0]}\n"
        f"🏆 Победы: {row[1]}\n"
        f"💔 Поражения: {row[2]}"
    )

async def balance_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u, c = update.effective_user, update.effective_chat
    player(u, c)
    await update.message.reply_text(f"💰 Баланс: {balance(u.id, c.id)} монет")

async def daily(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u, c = update.effective_user, update.effective_chat
    player(u, c)
    today = date.today().isoformat()
    row = db.execute(
        "SELECT last_daily FROM players WHERE user_id=? AND chat_id=?",
        (u.id, c.id)
    ).fetchone()
    if row[0] == today:
        await update.message.reply_text("🎁 Ты уже получил ежедневную награду!")
        return
    change(u.id, c.id, 500)
    db.execute(
        "UPDATE players SET last_daily=? WHERE user_id=? AND chat_id=?",
        (today, u.id, c.id)
    )
    db.commit()
    await update.message.reply_text("🎁 Ты получил 500 монет!")

async def casino(update, context, mode):
    u, c = update.effective_user, update.effective_chat
    player(u, c)
    try:
        bet = int(context.args[0])
        if bet < 1 or bet > 10000:
            raise ValueError
    except (IndexError, ValueError):
        await update.message.reply_text("Укажи ставку от 1 до 10000. Например: /coin 100")
        return

    if balance(u.id, c.id) < bet:
        await update.message.reply_text("Недостаточно монет!")
        return

    if mode == "coin":
        win = random.choice([True, False])
        message = "🪙 Выпал орёл!" if win else "🪙 Выпала решка!"
    elif mode == "dice":
        roll = random.randint(1, 6)
        win = roll >= 4
        message = f"🎲 Выпало число: {roll}"
    else:
        symbols = ["🍒", "🍋", "🍇", "⭐", "💎"]
        roll = [random.choice(symbols) for _ in range(3)]
        win = len(set(roll)) == 1 or len(set(roll)) == 2
        message = "🎰 " + " | ".join(roll)

    if win:
        change(u.id, c.id, bet)
        result(u.id, c.id, True)
        message += f"\n🎉 Победа! +{bet} монет"
    else:
        change(u.id, c.id, -bet)
        result(u.id, c.id, False)
        message += f"\n💸 Проигрыш! -{bet} монет"

    await update.message.reply_text(
        message + f"\n💰 Баланс: {balance(u.id, c.id)}"
    )

async def coin(update, context):
    await casino(update, context, "coin")

async def dice(update, context):
    await casino(update, context, "dice")

async def slots(update, context):
    await casino(update, context, "slots")

async def ask_question(update, context, mode):
    c = update.effective_chat
    questions = GENSHIN if mode == "genshin" else QUIZ
    question, answer = random.choice(questions)
    pending[c.id] = (clean(answer), time.time() + 60)
    await update.message.reply_text(
        f"{'🌌 Genshin-викторина' if mode == 'genshin' else '🧠 Викторина'}\n\n"
        f"{question}\n\n"
        "Ответь обычным сообщением. Время: 60 секунд."
    )

async def genshin(update, context):
    await ask_question(update, context, "genshin")

async def quiz(update, context):
    await ask_question(update, context, "quiz")

async def guess(update, context):
    c = update.effective_chat
    number = random.randint(1, 20)
    pending[c.id] = (str(number), time.time() + 60)
    await update.message.reply_text(
        "🔢 Я загадал число от 1 до 20!\n"
        "Пиши /answer и свой вариант. Например: /answer 12"
    )

async def answer(update, context):
    c = update.effective_chat
    if c.id not in pending:
        await update.message.reply_text("Сначала запусти игру /guess.")
        return
    try:
        value = clean(context.args[0])
    except IndexError:
        await update.message.reply_text("Напиши ответ после команды.")
        return
    correct, expires = pending[c.id]
    if time.time() > expires:
        del pending[c.id]
        await update.message.reply_text("Время вышло! Начни заново.")
    elif value == correct:
        player(update.effective_user, c)
        change(update.effective_user.id, c.id, 100)
        del pending[c.id]
        await update.message.reply_text("🎉 Правильно! +100 монет!")
    else:
        await update.message.reply_text("❌ Не угадал. Попробуй ещё!")

async def text_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    c = update.effective_chat
    if c.id not in pending or not update.message or not update.message.text:
        return
    correct, expires = pending[c.id]
    if time.time() > expires:
        del pending[c.id]
        return
    if clean(update.message.text) == correct:
        player(update.effective_user, c)
        change(update.effective_user.id, c.id, 100)
        del pending[c.id]
        await update.message.reply_text(
            f"🎉 Верно, {update.effective_user.first_name}! +100 монет!"
        )

async def duel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    if not msg.reply_to_message:
        await msg.reply_text("Ответь командой /duel на сообщение соперника.")
        return
    target = msg.reply_to_message.from_user
    challenger = update.effective_user
    if target.is_bot or target.id == challenger.id:
        await msg.reply_text("Нельзя вызвать на дуэль самого себя или бота.")
        return
    player(challenger, update.effective_chat)
    player(target, update.effective_chat)
    duel_id = uuid.uuid4().hex[:10]
    duels[duel_id] = (challenger.id, target.id, update.effective_chat.id)
    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("⚔️ Принять", callback_data=f"duel_yes:{duel_id}"),
        InlineKeyboardButton("Отказаться", callback_data=f"duel_no:{duel_id}")
    ]])
    await msg.reply_text(
        f"⚔️ {challenger.first_name} вызывает {target.first_name} на дуэль!",
        reply_markup=keyboard
    )

async def duel_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    action, duel_id = q.data.split(":")
    if duel_id not in duels:
        await q.edit_message_text("Эта дуэль уже завершена.")
        return
    challenger, target, chat_id = duels[duel_id]
    if q.from_user.id != target:
        await q.answer("Принять или отклонить вызов может только соперник.", show_alert=True)
        return
    del duels[duel_id]
    if action == "duel_no":
        await q.edit_message_text("Дуэль отклонена.")
        return
    winner = random.choice([challenger, target])
    loser = target if winner == challenger else challenger
    change(winner, chat_id, 200)
    change(loser, chat_id, -100 if balance(loser, chat_id) >= 100 else 0)
    result(winner, chat_id, True)
    result(loser, chat_id, False)
    await q.edit_message_text(
        f"⚔️ Дуэль завершена!\n🏆 Победитель: {winner == challenger and 'вызывающий' or 'соперник'}!\n"
        "Награда победителю: 200 монет."
    )

async def mafia_create(update: Update, context: ContextTypes.DEFAULT_TYPE):
    c = update.effective_chat
    mafia[c.id] = {"players": {}, "roles": {}, "votes": {}, "started": False}
    await update.message.reply_text(
        "🕵️ Комната мафии создана!\n"
        "Участники: /join\n"
        "Начать игру: /mafia_start\n"
        "Нужно минимум 4 игрока."
    )

async def mafia_join(update: Update, context: ContextTypes.DEFAULT_TYPE):
    c, u = update.effective_chat, update.effective_user
    if c.id not in mafia or mafia[c.id]["started"]:
        await update.message.reply_text("Сейчас нет открытой комнаты мафии.")
        return
    mafia[c.id]["players"][u.id] = u.first_name
    await update.message.reply_text(f"🕵️ {u.first_name} присоединился к мафии!")

async def mafia_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    c = update.effective_chat
    game = mafia.get(c.id)
    if not game or game["started"]:
        await update.message.reply_text("Сначала создай комнату командой /mafia.")
        return
    players = list(game["players"].items())
    if len(players) < 4:
        await update.message.reply_text("Нужно минимум 4 игрока.")
        return
    random.shuffle(players)
    game["started"] = True
    roles = ["Мафия", "Детектив"] + ["Мирный житель"] * (len(players) - 2)
    game["roles"] = dict(zip([p[0] for p in players], roles))
    for uid, role in game["roles"].items():
        try:
            await context.bot.send_message(uid, f"🕵️ Твоя роль: {role}")
        except Exception:
            pass
    await update.message.reply_text(
        "🌙 Игра началась! Роли отправлены в личные сообщения.\n"
        "Обсуждайте подозрения, затем голосуйте ответом на сообщение игрока: /vote\n"
        "После голосования используй /mafia_result."
    )

async def mafia_vote(update: Update, context: ContextTypes.DEFAULT_TYPE):
    c, u = update.effective_chat, update.effective_user
    game = mafia.get(c.id)
    target_msg = update.message.reply_to_message
    if not game or not game["started"] or not target_msg:
        await update.message.reply_text("Ответь командой /vote на сообщение игрока.")
        return
    target = target_msg.from_user
    if u.id not in game["roles"] or target.id not in game["roles"]:
        await update.message.reply_text("Голосовать могут только участники игры.")
        return
    if u.id == target.id:
        await update.message.reply_text("За себя голосовать нельзя.")
        return
    game["votes"][u.id] = target.id
    await update.message.reply_text(f"🗳️ Голос принят: {u.first_name}.")

async def mafia_result(update: Update, context: ContextTypes.DEFAULT_TYPE):
    c = update.effective_chat
    game = mafia.get(c.id)
    if not game or not game["started"] or not game["votes"]:
        await update.message.reply_text("Пока нет голосов.")
        return
    counts = {}
    for target in game["votes"].values():
        counts[target] = counts.get(target, 0) + 1
    highest = max(counts.values())
    winners = [uid for uid, count in counts.items() if count == highest]
    if len(winners) > 1:
        game["votes"] = {}
        await update.message.reply_text("🤝 Ничья! Голосование начнётся заново.")
        return
    eliminated = winners[0]
    name = game["players"].get(eliminated, "Игрок")
    role = game["roles"].pop(eliminated)
    game["players"].pop(eliminated, None)
    game["votes"] = {}
    await update.message.reply_text(f"⚖️ {name} исключён! Его роль: {role}.")
    mafia_left = sum(1 for r in game["roles"].values() if r == "Мафия")
    alive = len(game["roles"])
    if mafia_left == 0:
        await update.message.reply_text("🏆 Мирные жители победили!")
        del mafia[c.id]
    elif mafia_left >= alive - mafia_left:
        await update.message.reply_text("🏆 Мафия победила!")
        del mafia[c.id]

async def mafia_end(update: Update, context: ContextTypes.DEFAULT_TYPE):
    c = update.effective_chat
    if c.id in mafia:
        del mafia[c.id]
        await update.message.reply_text("🛑 Игра в мафию завершена.")
    else:
        await update.message.reply_text("Нет активной игры.")

def main():
    if not TOKEN:
        raise RuntimeError("Добавь BOT_TOKEN в переменные окружения Render.")
    app = Application.builder().token(TOKEN).build()

    commands = [
        ("start", start), ("help", help_cmd), ("games", games),
        ("profile", profile), ("balance", balance_cmd), ("daily", daily),
        ("coin", coin), ("dice", dice), ("slots", slots),
        ("genshin", genshin), ("quiz", quiz), ("guess", guess),
        ("answer", answer), ("duel", duel),
        ("mafia", mafia_create), ("join", mafia_join),
        ("mafia_start", mafia_start), ("vote", mafia_vote),
        ("mafia_result", mafia_result), ("mafia_end", mafia_end),
    ]
    for name, handler in commands:
        app.add_handler(CommandHandler(name, handler))

    app.add_handler(CallbackQueryHandler(duel_button, pattern=r"^duel_(yes|no):"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_answer))

    print("NeveletGame запущен!")
    app.run_polling()

if __name__ == "__main__":
    main()
