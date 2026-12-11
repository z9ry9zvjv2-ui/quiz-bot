import os, re, json, secrets
from telegram import Update
from telegram.ext import (Application, CommandHandler, MessageHandler,
                          PollAnswerHandler, ContextTypes, filters)

DB = "quizzes.json"
quizzes = json.load(open(DB, encoding="utf-8")) if os.path.exists(DB) else {}

def save():
    json.dump(quizzes, open(DB, "w", encoding="utf-8"), ensure_ascii=False)

def parse(text):
    lines = [l.strip() for l in text.strip().splitlines() if l.strip()]
    title = "Test"
    if lines and lines[0].startswith("#"):
        title = lines.pop(0).lstrip("# ").strip() or title
    qs, cur = [], None
    for l in lines:
        a = re.match(r"^(javob|answer)\s*[:\-]\s*([A-Ja-j])", l, re.I)
        e = re.match(r"^(izoh|explanation)\s*[:\-]\s*(.+)", l, re.I)
        o = re.match(r"^([A-Ja-j])[.)]\s*(.+)", l)
        q = re.match(r"^\d+[.)]\s*(.+)", l)
        if a and cur:
            cur["a"] = ord(a.group(2).upper()) - 65
        elif e and cur:
            cur["e"] = e.group(2)[:200]
        elif o and cur:
            cur["o"].append(o.group(2)[:100])
        elif q:
            cur = {"q": q.group(1)[:280], "o": [], "a": None}
            qs.append(cur)
    for n, x in enumerate(qs, 1):
        if not (2 <= len(x["o"]) <= 10) or x["a"] is None or x["a"] >= len(x["o"]):
            raise ValueError(f"{n}-savolda xato (variantlar 2–10 ta va 'Javob:' bo‘lishi kerak)")
    if not qs:
        raise ValueError("Savollar topilmadi")
    return {"title": title, "q": qs}

HELP = ("Salom! Men quiz botman.\n\n"
        "1) Menga shaxsiy chatda test matnini yuboring — saqlayman va kod beraman.\n"
        "2) Testni guruhga qo‘shib, guruhda /run KOD deb yozing.\n"
        "3) Tugagach /result — natijalar jadvali.\n\n"
        "Test formati:\n# Mavzu\n1. Savol?\nA) bir\nB) ikki\nJavob: B")

async def start(u: Update, c: ContextTypes.DEFAULT_TYPE):
    await u.message.reply_text(HELP)

async def receive(u: Update, c: ContextTypes.DEFAULT_TYPE):
    try:
        z = parse(u.message.text)
    except ValueError as err:
        await u.message.reply_text(f"❌ {err}\n\n/start — formatni ko‘ring.")
        return
    code = secrets.token_hex(2)
    z["owner"] = u.effective_user.id
    quizzes[code] = z
    save()
    await u.message.reply_text(
        f"✅ «{z['title']}» saqlandi ({len(z['q'])} ta savol).\n"
        f"Kod: {code}\nGuruhda yozing: /run {code}")

async def run(u: Update, c: ContextTypes.DEFAULT_TYPE):
    if not c.args or c.args[0] not in quizzes:
        await u.message.reply_text("Kod noto‘g‘ri. Masalan: /run ab12")
        return
    z, chat = quizzes[c.args[0]], u.effective_chat.id
    c.bot_data.setdefault("scores", {})[chat] = {}
    c.bot_data.setdefault("last", {})[chat] = z["title"]
    await c.bot.send_message(chat, f"🏁 «{z['title']}» boshlandi! Hammaga omad.")
    for i, x in enumerate(z["q"], 1):
        m = await c.bot.send_poll(
            chat, f"{i}. {x['q']}", x["o"], type="quiz",
            correct_option_id=x["a"], explanation=x.get("e"),
            is_anonymous=False)
        c.bot_data.setdefault("polls", {})[m.poll.id] = {"chat": chat, "c": x["a"]}
    await c.bot.send_message(chat, "Tugatgach /result bosing.")

async def answer(u: Update, c: ContextTypes.DEFAULT_TYPE):
    a = u.poll_answer
    p = c.bot_data.get("polls", {}).get(a.poll_id)
    if not p or not a.user:
        return
    row = c.bot_data["scores"].setdefault(p["chat"], {}).setdefault(
        a.user.id, [a.user.full_name, 0])
    if a.option_ids and a.option_ids[0] == p["c"]:
        row[1] += 1

async def result(u: Update, c: ContextTypes.DEFAULT_TYPE):
    chat = u.effective_chat.id
    sc = c.bot_data.get("scores", {}).get(chat)
    if not sc:
        await u.message.reply_text("Hali natija yo‘q.")
        return
    top = sorted(sc.values(), key=lambda r: -r[1])
    medals = ["🥇", "🥈", "🥉"]
    txt = f"🏆 «{c.bot_data['last'][chat]}» natijalari:\n" + "\n".join(
        f"{medals[i] if i < 3 else str(i+1)+'.'} {n} — {s}" for i, (n, s) in enumerate(top))
    await u.message.reply_text(txt)

app = Application.builder().token(os.environ["TELEGRAM_TOKEN"]).build()
app.add_handler(CommandHandler(["start", "help"], start))
app.add_handler(CommandHandler("run", run))
app.add_handler(CommandHandler("result", result))
app.add_handler(PollAnswerHandler(answer))
app.add_handler(MessageHandler(
    filters.TEXT & ~filters.COMMAND & filters.ChatType.PRIVATE, receive))
app.run_polling(allowed_updates=Update.ALL_TYPES)
