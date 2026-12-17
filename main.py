import os, sqlite3, logging, html
from contextlib import closing
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, MessageHandler,
    ConversationHandler, ContextTypes, filters
)

TOKEN = os.getenv("9165575830:AAFi4-ovuZr-OtvFx55C0tQX3S7NWLfsK-g", "").strip()
ADMIN_ID = int(os.getenv("8906632086", "0") or "0")
DB_PATH = os.getenv("DB_PATH", "raad_room.db")
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("RAAD")

CATS = {
    "termux": "⌨️ غرفة Termux",
    "ai": "🧠 ذكاء اصطناعي متقدم",
    "sites": "🌐 مواقع وأدوات مهمة",
    "apps": "📱 تطبيقات الأمن السيبراني",
    "wa": "🟢 WhatsApp: الحماية والاسترجاع",
    "phone": "📟 أسرار الهاتف وأكواد آمنة",
}
ADD_CAT, ADD_TITLE, ADD_URL, ADD_DESC = range(4)
EDIT_TITLE, EDIT_URL, EDIT_DESC = range(4, 7)

SEED = [
("termux","الموقع الرسمي لـ Termux","https://termux.dev/","بيئة طرفية لأندرويد. استخدمها لتعلم لينكس والبرمجة على جهازك."),
("termux","مستودع Termux على GitHub","https://github.com/termux/termux-app","المصدر الرسمي للمشروع والتحديثات."),
("termux","دليل أوامر Linux","https://linuxcommand.org/","مرجع لتعلم أوامر لينكس الأساسية."),
("ai","ChatGPT","https://chatgpt.com/","مساعد للشرح والبرمجة والتعلم."),
("ai","Google AI Studio","https://aistudio.google.com/","تجربة وبناء نماذج وتطبيقات ذكاء اصطناعي."),
("ai","Hugging Face","https://huggingface.co/","نماذج وأدوات ومشاريع تعلم آلي."),
("sites","OWASP Top 10","https://owasp.org/www-project-top-ten/","تعلم أشهر مخاطر أمن تطبيقات الويب وطرق الوقاية."),
("sites","PortSwigger Web Security Academy","https://portswigger.net/web-security","مختبرات تعليمية قانونية لأمن الويب."),
("sites","Have I Been Pwned","https://haveibeenpwned.com/","تحقق من ظهور بريدك في تسريبات منشورة؛ لا تدخل كلمات مرورك."),
("apps","PCAPdroid","https://github.com/emanuele-f/PCAPdroid","مراقبة اتصالات الشبكة على جهازك لأغراض الخصوصية والتشخيص."),
("apps","F-Droid","https://f-droid.org/","متجر تطبيقات مفتوحة المصدر؛ راجع صلاحيات كل تطبيق."),
("apps","WiFiman","https://www.wifiman.com/","أداة لفحص شبكتك وأجهزتك بإذن صاحب الشبكة."),
("wa","مركز مساعدة واتساب","https://faq.whatsapp.com/","إرشادات تأمين الحساب وحل مشاكل الحظر والاستئناف الرسمي."),
("wa","الأمان في واتساب","https://www.whatsapp.com/security/","نصائح حماية الحساب والتحقق بخطوتين."),
("wa","الإبلاغ عن مشكلة واتساب","https://www.whatsapp.com/contact/","قنوات التواصل الرسمية؛ لا توجد طريقة شرعية لحظر حساب شخص آخر."),
("phone","مساعدة Google Android","https://support.google.com/android/","إعدادات وأكواد ومعلومات حسب نوع الجهاز وإصدار أندرويد."),
("phone","Samsung Support","https://www.samsung.com/eg/support/","أدلة وأكواد وخدمات أجهزة سامسونج حسب الموديل."),
("phone","Android Debug Bridge","https://developer.android.com/tools/adb","أداة مطور رسمية لإدارة جهازك المتصل بإذن."),
]

def connect():
    return sqlite3.connect(DB_PATH)

def init_db():
    with closing(connect()) as c:
        c.execute("""CREATE TABLE IF NOT EXISTS entries(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL, title TEXT NOT NULL,
            url TEXT NOT NULL, description TEXT DEFAULT '')""")
        c.execute("""CREATE TABLE IF NOT EXISTS users(
            user_id INTEGER PRIMARY KEY, username TEXT DEFAULT '',
            first_name TEXT DEFAULT '')""")
        count = c.execute("SELECT COUNT(*) FROM entries").fetchone()[0]
        if count == 0:
            c.executemany("INSERT INTO entries(category,title,url,description) VALUES(?,?,?,?)", SEED)
        c.commit()

def admin(uid): return ADMIN_ID != 0 and uid == ADMIN_ID
def esc(s): return html.escape(str(s or ""), quote=True)

def home_kb():
    keys = list(CATS.items())
    rows = []
    for i in range(0, len(keys), 2):
        row = [InlineKeyboardButton(keys[i][1], callback_data=f"cat:{keys[i][0]}")]
        if i+1 < len(keys): row.append(InlineKeyboardButton(keys[i+1][1], callback_data=f"cat:{keys[i+1][0]}"))
        rows.append(row)
    rows += [[InlineKeyboardButton("🧭 قواعد الغرفة", callback_data="rules")]]
    return InlineKeyboardMarkup(rows)

def panel_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ إضافة محتوى", callback_data="panel_add")],
        [InlineKeyboardButton("🛠️ إدارة / تعديل / حذف", callback_data="panel_manage")],
        [InlineKeyboardButton("📊 الإحصائيات", callback_data="panel_stats")],
        [InlineKeyboardButton("🏠 القائمة الرئيسية", callback_data="home")]
    ])

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    with closing(connect()) as c:
        c.execute("INSERT INTO users(user_id,username,first_name) VALUES(?,?,?) ON CONFLICT(user_id) DO UPDATE SET username=excluded.username, first_name=excluded.first_name",
                  (u.id, u.username or "", u.first_name or ""))
        c.commit()
    msg = ("<b>╔═══『 RAAD // HACK ROOM 』═══╗</b>\n"
           " <code>ACCESS GRANTED • SECURE LEARNING NODE</code>\n\n"
           "أهلاً بك في غرفة رعد التقنية.\n"
           "اختر وحدة من الوحدات للوصول إلى الأدوات والمراجع والشروحات.\n\n"
           "<i>المعرفة قوة — استخدمها للحماية والتعلم فقط.</i>")
    await update.message.reply_text(msg, parse_mode="HTML", reply_markup=home_kb())

async def help_cmd(update, context):
    text = "الأوامر:\n/start — فتح الغرفة\n/help — المساعدة"
    if admin(update.effective_user.id):
        text += "\n/panel — لوحة المشرف\n/cancel — إلغاء الإدخال"
    await update.message.reply_text(text)

async def panel(update, context):
    if not admin(update.effective_user.id):
        return await update.message.reply_text("⛔ هذه اللوحة للمشرف فقط.")
    await update.message.reply_text("<b>RAAD CONTROL CENTER</b>\nاختر عملية:", parse_mode="HTML", reply_markup=panel_kb())

async def show_cat(q, cat):
    if cat not in CATS: return
    with closing(connect()) as c:
        rows = c.execute("SELECT id,title,url,description FROM entries WHERE category=? ORDER BY id DESC", (cat,)).fetchall()
    body = f"<b>{esc(CATS[cat])}</b>\n<code>━━━━━━━━━━━━━━━━━━</code>\n\n"
    if not rows: body += "لا توجد عناصر في هذا القسم حالياً."
    for eid,title,url,desc in rows:
        body += f"▸ <b>{esc(title)}</b>\n"
        if desc: body += f"<i>{esc(desc)}</i>\n"
        body += f'↳ <a href="{esc(url)}">فتح المصدر</a>\n\n'
    body += "\n<code>استخدم المصادر الرسمية وتحقق من الروابط قبل إدخال بياناتك.</code>"
    await q.edit_message_text(body, parse_mode="HTML", disable_web_page_preview=True,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("↩ العودة للغرفة", callback_data="home")]]))

async def callbacks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    d = q.data
    if d == "home":
        await q.edit_message_text("<b>RAAD // HACK ROOM</b>\nحدد القسم المطلوب:", parse_mode="HTML", reply_markup=home_kb())
    elif d.startswith("cat:"):
        await show_cat(q, d.split(":")[1])
    elif d == "rules":
        await q.edit_message_text(
            "<b>قواعد غرفة رعد</b>\n"
            "• التعلم والاختبار على أجهزتك أو بيئات لديك تصريح باستخدامها.\n"
            "• لا اختراق حسابات أو شبكات الغير.\n"
            "• لا حظر جماعي أو إساءة استخدام البلاغات.\n"
            "• قسم واتساب مخصص للحماية والاستئناف الرسمي واسترجاع الحساب.\n"
            "• لا تشارك كلمات المرور أو رموز التحقق مع أي موقع.",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("↩ رجوع", callback_data="home")]])
        )
    elif d == "panel_add" and admin(q.from_user.id):
        rows = [[InlineKeyboardButton(v, callback_data=f"pick:{k}")] for k,v in CATS.items()]
        await q.edit_message_text("اختر القسم لإضافة مادة:", reply_markup=InlineKeyboardMarkup(rows))
    elif d.startswith("pick:") and admin(q.from_user.id):
        context.user_data["cat"] = d.split(":")[1]
        await q.edit_message_text("أرسل عنوان المادة:")
        return ADD_TITLE
    elif d == "panel_manage" and admin(q.from_user.id):
        rows = [[InlineKeyboardButton(v, callback_data=f"manage:{k}")] for k,v in CATS.items()]
        await q.edit_message_text("اختر القسم:", reply_markup=InlineKeyboardMarkup(rows))
    elif d.startswith("manage:") and admin(q.from_user.id):
        cat = d.split(":")[1]
        with closing(connect()) as c:
            rows = c.execute("SELECT id,title FROM entries WHERE category=? ORDER BY id DESC LIMIT 40", (cat,)).fetchall()
        buttons = [[InlineKeyboardButton("✏️ "+t[:25], callback_data=f"edit:{i}"),
                    InlineKeyboardButton("🗑 حذف", callback_data=f"del:{i}")] for i,t in rows]
        buttons.append([InlineKeyboardButton("↩ لوحة المشرف", callback_data="panel")])
        await q.edit_message_text("اختر مادة للتعديل أو الحذف:", reply_markup=InlineKeyboardMarkup(buttons))
    elif d.startswith("del:") and admin(q.from_user.id):
        eid = int(d.split(":")[1])
        with closing(connect()) as c:
            c.execute("DELETE FROM entries WHERE id=?", (eid,)); c.commit()
        await q.edit_message_text("🗑 تم حذف المادة.", reply_markup=panel_kb())
    elif d.startswith("edit:") and admin(q.from_user.id):
        context.user_data["edit_id"] = int(d.split(":")[1])
        await q.edit_message_text("أرسل العنوان الجديد:")
        return EDIT_TITLE
    elif d == "panel_stats" and admin(q.from_user.id):
        with closing(connect()) as c:
            users = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            entries = c.execute("SELECT COUNT(*) FROM entries").fetchone()[0]
        await q.edit_message_text(f"📊 المستخدمون: {users}\n📚 المواد: {entries}", reply_markup=panel_kb())
    elif d == "panel" and admin(q.from_user.id):
        await q.edit_message_text("RAAD CONTROL CENTER", reply_markup=panel_kb())
    return

async def add_title(update, context):
    context.user_data["title"] = update.message.text.strip()[:120]
    await update.message.reply_text("أرسل رابطاً يبدأ بـ https://")
    return ADD_URL

async def add_url(update, context):
    url = update.message.text.strip()
    if not url.startswith("https://"):
        await update.message.reply_text("الرابط يجب أن يبدأ بـ https:// — أعد إرساله.")
        return ADD_URL
    context.user_data["url"] = url[:500]
    await update.message.reply_text("أرسل وصفاً مختصراً أو اكتب - بدون وصف.")
    return ADD_DESC

async def add_desc(update, context):
    desc = "" if update.message.text.strip() == "-" else update.message.text.strip()[:600]
    with closing(connect()) as c:
        c.execute("INSERT INTO entries(category,title,url,description) VALUES(?,?,?,?)",
                  (context.user_data["cat"], context.user_data["title"], context.user_data["url"], desc))
        c.commit()
    await update.message.reply_text("✅ تمت إضافة المادة إلى المكتبة.", reply_markup=panel_kb())
    return ConversationHandler.END

async def edit_title(update, context):
    context.user_data["new_title"] = update.message.text.strip()[:120]
    await update.message.reply_text("أرسل الرابط الجديد (https://):")
    return EDIT_URL

async def edit_url(update, context):
    url = update.message.text.strip()
    if not url.startswith("https://"):
        await update.message.reply_text("الرابط غير صالح. أعد إرساله.")
        return EDIT_URL
    context.user_data["new_url"] = url[:500]
    await update.message.reply_text("أرسل الوصف الجديد أو - لمسحه:")
    return EDIT_DESC

async def edit_desc(update, context):
    desc = "" if update.message.text.strip() == "-" else update.message.text.strip()[:600]
    with closing(connect()) as c:
        c.execute("UPDATE entries SET title=?,url=?,description=? WHERE id=?",
                  (context.user_data["new_title"], context.user_data["new_url"], desc, context.user_data["edit_id"]))
        c.commit()
    await update.message.reply_text("✅ تم تعديل المادة.", reply_markup=panel_kb())
    return ConversationHandler.END

async def cancel(update, context):
    context.user_data.clear()
    await update.message.reply_text("تم إلغاء العملية.")
    return ConversationHandler.END

def main():
    if not TOKEN: raise RuntimeError("ضع BOT_TOKEN في متغيرات البيئة.")
    if not ADMIN_ID: raise RuntimeError("ضع ADMIN_ID في متغيرات البيئة.")
    init_db()
    app = Application.builder().token(TOKEN).build()
    add_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(callbacks, pattern=r"^pick:")],
        states={ADD_TITLE:[MessageHandler(filters.TEXT & ~filters.COMMAND, add_title)],
                ADD_URL:[MessageHandler(filters.TEXT & ~filters.COMMAND, add_url)],
                ADD_DESC:[MessageHandler(filters.TEXT & ~filters.COMMAND, add_desc)]},
        fallbacks=[CommandHandler("cancel", cancel)], per_message=False)
    edit_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(callbacks, pattern=r"^edit:\d+$")],
        states={EDIT_TITLE:[MessageHandler(filters.TEXT & ~filters.COMMAND, edit_title)],
                EDIT_URL:[MessageHandler(filters.TEXT & ~filters.COMMAND, edit_url)],
                EDIT_DESC:[MessageHandler(filters.TEXT & ~filters.COMMAND, edit_desc)]},
        fallbacks=[CommandHandler("cancel", cancel)], per_message=False)
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("panel", panel))
    app.add_handler(add_conv)
    app.add_handler(edit_conv)
    app.add_handler(CallbackQueryHandler(callbacks))
    log.info("RAAD HACK ROOM online")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
