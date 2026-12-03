import os, asyncio, logging
from datetime import datetime, timezone
import aiohttp
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters
from storage import *

load_dotenv()
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
API_KEY = os.getenv("OPENROUTER_API_KEY", "").strip()
MODEL = os.getenv("OPENROUTER_MODEL", "openrouter/free").strip()
ANALYZE_EVERY = max(10, int(os.getenv("ANALYZE_EVERY", "30")))
MAX_CONTEXT = max(30, int(os.getenv("MAX_CONTEXT_MESSAGES", "100")))
log = logging.getLogger("chronicle")
logging.basicConfig(level=logging.INFO)

LORE_STYLE = """Ты — летописец и собеседник из мира книг «Сломанный сказ». Поддерживай атмосферу странного фэнтези: трактиры, артефакты, дороги между мирами, суховатый юмор, ощущение древней истории за обычными словами.
Не утверждай, что вымышленные события реально происходили. Не выдумывай канон книг: если не знаешь деталь, обходи её или говори загадочно, но не выдавай догадку за факт. Не копируй дословно большие фрагменты книг.
В общении будь живым участником беседы, а не постоянно говорящим пафосными загадками. Подстраивайся под тон группы, отвечай естественно, иногда с иронией. Не превращай каждый ответ в монолог.
Портреты — только развлекательные впечатления по переписке, не диагнозы и не утверждения о реальной личности. Не делай выводов о здоровье, политике, религии, этничности, сексуальности и других чувствительных характеристиках. Не унижай участников. Различай факты, шутки и предположения."""

async def ask_ai(system, prompt, temperature=0.75):
    if not API_KEY:
        raise RuntimeError("Не задан OPENROUTER_API_KEY в .env")
    payload = {"model": MODEL, "messages":[{"role":"system","content":system},{"role":"user","content":prompt}], "temperature":temperature}
    headers = {"Authorization":f"Bearer {API_KEY}","Content-Type":"application/json","HTTP-Referer":"https://openrouter.ai/","X-Title":"Slomaniy Skaz Chronicle"}
    timeout = aiohttp.ClientTimeout(total=90)
    async with aiohttp.ClientSession(timeout=timeout) as s:
        async with s.post("https://openrouter.ai/api/v1/chat/completions",json=payload,headers=headers) as r:
            data = await r.json()
            if r.status >= 400: raise RuntimeError(f"OpenRouter HTTP {r.status}: {data}")
            return data["choices"][0]["message"]["content"].strip()

def display(user):
    name = " ".join(x for x in [user.first_name,user.last_name] if x) or "Путник"
    return f"@{user.username}" if user.username else name

async def admin(update):
    m = await update.effective_chat.get_member(update.effective_user.id)
    return m.status in ("administrator","creator")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text("Я — летописец этой таверны. Могу поддержать разговор в духе «Сломанного сказа», вести хронику и составлять игровые портреты по переписке. Сбор сообщений включается администратором командой /enable только после уведомления участников. Команды: /help")

async def help_cmd(update, context):
    await update.effective_message.reply_text(
        "/enable — включить сбор новых сообщений (админ; сначала предупредите группу)\n"
        "/disable — остановить сбор\n/portrait — ваш портрет; ответьте этой командой на сообщение другого участника\n"
        "/lore — хроника группы\n/analyze — обновить портреты и хронику (админ)\n"
        "Чтобы поговорить со мной, ответьте на моё сообщение или упомяните меня. Я не читаю старую историю."
    )

async def enable(update, context):
    if not await admin(update):
        await update.effective_message.reply_text("Эту печать может поставить только администратор.")
        return
    set_enabled(update.effective_chat.id, True)
    await update.effective_message.reply_text("Печать летописи поставлена. С этого момента сохраняются только новые текстовые сообщения. Пусть каждый знает, что его слова попадут в хронику.")

async def disable(update, context):
    if not await admin(update):
        await update.effective_message.reply_text("Снять печать может только администратор.")
        return
    set_enabled(update.effective_chat.id, False)
    await update.effective_message.reply_text("Летопись остановлена. Новые сообщения больше не сохраняются.")

async def on_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg, user, chat = update.effective_message, update.effective_user, update.effective_chat
    if not msg or not user or user.is_bot or not msg.text: return
    if is_enabled(chat.id):
        save_message(chat.id,user.id,display(user),msg.text,msg.message_id,datetime.now(timezone.utc).isoformat())
        if count_unanalysed(chat.id) >= ANALYZE_EVERY:
            asyncio.create_task(safe_analyze(chat.id))
    me = context.bot.username
    mentioned = bool(me and f"@{me.lower()}" in msg.text.lower())
    replying = bool(msg.reply_to_message and msg.reply_to_message.from_user and msg.reply_to_message.from_user.id == context.bot.id)
    if mentioned or replying:
        await respond(update, context)

async def respond(update, context):
    msg = update.effective_message
    chat_id = update.effective_chat.id
    await context.bot.send_chat_action(chat_id,"typing")
    history = get_recent_messages(chat_id, 18) if is_enabled(chat_id) else []
    lore = get_group_summary(chat_id) or "Хроника пока не написана."
    context_text = "\n".join(f"{x['display_name']}: {x['message'][:500]}" for x in history[-18:])
    prompt = f"Хроника группы:\n{lore[:2500]}\n\nНедавний разговор:\n{context_text}\n\nСообщение собеседника ({display(update.effective_user)}):\n{msg.text}\n\nОтветь непосредственно на его сообщение. Обычно 1–5 предложений. Не пересказывай хронику без необходимости."
    try:
        answer = await ask_ai(LORE_STYLE,prompt)
        for i in range(0,len(answer),3900):
            await msg.reply_text(answer[i:i+3900])
    except Exception:
        log.exception("reply failed")
        await msg.reply_text("Похоже, в междумирье сейчас помехи. Попробуй позвать меня ещё раз чуть позже.")

async def safe_analyze(chat_id):
    try: await update_encyclopedia(chat_id)
    except Exception: log.exception("analysis failed")

async def update_encyclopedia(chat_id):
    rows = get_recent_messages(chat_id,MAX_CONTEXT,only_unanalysed=True)
    if len(rows) < 5: return
    grouped={}
    for r in rows: grouped.setdefault((r["user_id"],r["display_name"]),[]).append(r["message"])
    for (uid,name),messages in grouped.items():
        old=get_profile(chat_id,uid) or "Портрета пока нет."
        prompt=f"Предыдущий портрет:\n{old}\n\nНовые реплики {name}:\n" + "\n".join("- "+m[:900] for m in messages[-30:]) + "\n\nОбнови короткий портрет: наблюдения по переписке, манера общения, шуточный фэнтезийный образ. Не выдумывай биографию."
        result=await ask_ai(LORE_STYLE,prompt,0.55)
        save_profile(chat_id,uid,name,result)
    old_lore=get_group_summary(chat_id) or "Хроника начинается."
    prompt=f"Предыдущая хроника:\n{old_lore}\n\nНовые сообщения:\n"+"\n".join(f"{r['display_name']}: {r['message'][:600]}" for r in rows[-80:])+"\n\nПродолжи летопись: темы, повторяющиеся шутки, события и внутренние мемы. Сохраняй атмосферу странного фэнтези, но не превращай обычные разговоры в выдуманные факты."
    save_group_summary(chat_id,await ask_ai(LORE_STYLE,prompt,0.55))
    mark_analysed([r["id"] for r in rows])

async def portrait(update, context):
    target=update.effective_user
    if update.effective_message.reply_to_message and update.effective_message.reply_to_message.from_user:
        target=update.effective_message.reply_to_message.from_user
    profile=get_profile(update.effective_chat.id,target.id)
    await update.effective_message.reply_text(profile or "Портрет ещё не проявился. Нужны новые сообщения и включённая летопись.")

async def lore_cmd(update, context):
    await update.effective_message.reply_text(get_group_summary(update.effective_chat.id) or "Книга пока чиста. Летопись появится после накопления сообщений и анализа.")

async def analyze(update, context):
    if not await admin(update):
        await update.effective_message.reply_text("Эта команда доступна только администраторам.")
        return
    await update.effective_message.reply_text("Перелистываю записи…")
    await safe_analyze(update.effective_chat.id)
    await update.effective_message.reply_text("Готово. Если записей пока мало, новые портреты могли не появиться.")

def main():
    if not TOKEN: raise SystemExit("Добавь TELEGRAM_BOT_TOKEN в .env")
    init_db()
    app=Application.builder().token(TOKEN).build()
    for name,fn in [("start",start),("help",help_cmd),("enable",enable),("disable",disable),("portrait",portrait),("lore",lore_cmd),("analyze",analyze)]:
        app.add_handler(CommandHandler(name,fn))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,on_message))
    log.info("Chronicle bot started")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__=="__main__": main()
