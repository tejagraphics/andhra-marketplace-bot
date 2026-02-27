import logging
import uuid
import sqlite3
import os
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ConversationHandler,
    ContextTypes,
    filters,
)

# ================= CONFIG =================
TOKEN = os.environ.get("TOKEN")

CHANNEL_USERNAME = "@freelanceandhra"
ADMIN_ID = 6353466456  # <-- PUT YOUR TELEGRAM NUMERIC ID HERE
# ==========================================

logging.basicConfig(level=logging.INFO)

# ================= DATABASE =================
conn = sqlite3.connect("marketplace.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    telegram_id INTEGER PRIMARY KEY,
    name TEXT,
    username TEXT,
    district TEXT,
    skills TEXT,
    portfolio TEXT,
    karma INTEGER DEFAULT 0,
    status TEXT DEFAULT 'pending'
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS jobs (
    job_id TEXT PRIMARY KEY,
    client_id INTEGER,
    district TEXT,
    type TEXT,
    budget TEXT,
    description TEXT,
    status TEXT,
    selected_freelancer INTEGER
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id TEXT,
    freelancer_id INTEGER,
    proposal TEXT
)
""")

conn.commit()

# ================= STATES =================
REG_NAME, REG_DISTRICT, REG_SKILLS, REG_PORTFOLIO = range(4)
CLIENT_DISTRICT, CLIENT_TYPE, CLIENT_BUDGET, CLIENT_DESC = range(4, 8)
APPLY_PROPOSAL = 100

# ================= START =================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🚀 Andhra Freelance Network\n\n"
        "/register - Register as Freelancer\n"
        "/postjob - Post Job\n"
        "/apply JOB_ID - Apply\n"
        "/select JOB_ID F-ID - Select\n"
        "/complete JOB_ID - Complete\n"
        "/karma - View Karma"
    )

# ================= REGISTER FLOW =================

async def register_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Enter Your Full Name:")
    return REG_NAME

async def reg_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["name"] = update.message.text
    await update.message.reply_text("Enter Your District:")
    return REG_DISTRICT

async def reg_district(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["district"] = update.message.text
    await update.message.reply_text("Enter Your Skills:")
    return REG_SKILLS

async def reg_skills(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["skills"] = update.message.text
    await update.message.reply_text(
        "📸 Send your Instagram page link that contains your edits.\n\n"
        "⚠ I will DM you within 30 minutes.\n"
        "Reply there to verify ownership."
    )
    return REG_PORTFOLIO

async def reg_portfolio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user
    portfolio = update.message.text

    cursor.execute("""
    INSERT OR REPLACE INTO users
    (telegram_id, name, username, district, skills, portfolio, karma, status)
    VALUES (?, ?, ?, ?, ?, ?, COALESCE((SELECT karma FROM users WHERE telegram_id=?),0), 'pending')
    """, (
        user.id,
        context.user_data["name"],
        user.username,
        context.user_data["district"],
        context.user_data["skills"],
        portfolio,
        user.id
    ))

    conn.commit()

    # User confirmation
    await update.message.reply_text(
        "✅ Registration Submitted!\n\n"
        "⏳ Status: Pending Verification\n\n"
        "I will DM you on Instagram within 30 minutes.\n"
        "After verification, you will receive approval message here."
    )

    # Admin notification
    await context.bot.send_message(
        chat_id=ADMIN_ID,
        text=(
            "🔔 New Freelancer Pending Approval\n\n"
            f"Name: {context.user_data['name']}\n"
            f"Telegram: @{user.username}\n"
            f"Telegram ID: {user.id}\n"
            f"District: {context.user_data['district']}\n"
            f"Skills: {context.user_data['skills']}\n"
            f"Instagram: {portfolio}\n\n"
            f"Approve using:\n/approve {user.id}"
        )
    )

    return ConversationHandler.END

# ================= APPROVE =================

async def approve(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.from_user.id != ADMIN_ID:
        await update.message.reply_text("Not authorized.")
        return

    if not context.args:
        await update.message.reply_text("Usage: /approve TELEGRAM_ID")
        return

    freelancer_id = int(context.args[0])

    cursor.execute("UPDATE users SET status='approved' WHERE telegram_id=?", (freelancer_id,))
    conn.commit()

    await context.bot.send_message(
        freelancer_id,
        "🎉 You are VERIFIED and APPROVED!\nYou can now apply for jobs."
    )

    await update.message.reply_text("✅ Freelancer Approved.")

# ================= POST JOB =================

async def post_job_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Enter District:")
    return CLIENT_DISTRICT

async def client_district(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["district"] = update.message.text
    await update.message.reply_text("Enter Work Type:")
    return CLIENT_TYPE

async def client_type(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["type"] = update.message.text
    await update.message.reply_text("Enter Budget:")
    return CLIENT_BUDGET

async def client_budget(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["budget"] = update.message.text
    await update.message.reply_text("Enter Description:")
    return CLIENT_DESC

async def client_desc(update: Update, context: ContextTypes.DEFAULT_TYPE):
    job_id = "AP-" + str(uuid.uuid4())[:6]

    cursor.execute("""
    INSERT INTO jobs VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        job_id,
        update.message.from_user.id,
        context.user_data["district"],
        context.user_data["type"],
        context.user_data["budget"],
        update.message.text,
        "open",
        None
    ))

    conn.commit()

    job_text = (
        f"🔥 NEW JOB\n\n"
        f"🆔 Job ID:\n`{job_id}`\n\n"
        f"📍 {context.user_data['district']}\n"
        f"💰 {context.user_data['budget']}\n"
        f"🎬 {context.user_data['type']}\n\n"
        f"Apply:\n`/apply {job_id}`"
    )

    await context.bot.send_message(
        CHANNEL_USERNAME,
        job_text,
        parse_mode="Markdown"
    )

    await update.message.reply_text(
        f"✅ Job Posted!\n\nCopy ID:\n`{job_id}`",
        parse_mode="Markdown"
    )

    return ConversationHandler.END

# ================= APPLY =================

async def apply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Usage: /apply JOB_ID")
        return ConversationHandler.END

    job_id = context.args[0]
    user = update.message.from_user

    cursor.execute("SELECT status FROM users WHERE telegram_id=?", (user.id,))
    user_status = cursor.fetchone()

    if not user_status:
        await update.message.reply_text("You must /register first.")
        return ConversationHandler.END

    if user_status[0] != "approved":
        await update.message.reply_text("⏳ Your account is not verified yet.")
        return ConversationHandler.END

    cursor.execute("SELECT status FROM jobs WHERE job_id=?", (job_id,))
    job = cursor.fetchone()

    if not job or job[0] != "open":
        await update.message.reply_text("❌ Job not available.")
        return ConversationHandler.END

    context.user_data["apply_job_id"] = job_id
    await update.message.reply_text("Send your proposal:")
    return APPLY_PROPOSAL

async def receive_proposal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    job_id = context.user_data["apply_job_id"]
    user = update.message.from_user

    cursor.execute("""
    INSERT INTO applications (job_id, freelancer_id, proposal)
    VALUES (?, ?, ?)
    """, (job_id, user.id, update.message.text))

    conn.commit()
    app_id = cursor.lastrowid

    cursor.execute("SELECT client_id FROM jobs WHERE job_id=?", (job_id,))
    client_id = cursor.fetchone()[0]

    proposal_text = (
        f"📩 Proposal for {job_id}\n\n"
        f"Freelancer ID: F-{app_id}\n\n"
        f"{update.message.text}\n\n"
        f"Select:\n`/select {job_id} F-{app_id}`"
    )

    await context.bot.send_message(client_id, proposal_text, parse_mode="Markdown")
    await update.message.reply_text("✅ Proposal Sent.")
    return ConversationHandler.END

# ================= MAIN =================

def main():
    app = ApplicationBuilder().token(TOKEN).build()

    register_handler = ConversationHandler(
        entry_points=[CommandHandler("register", register_start)],
        states={
            REG_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, reg_name)],
            REG_DISTRICT: [MessageHandler(filters.TEXT & ~filters.COMMAND, reg_district)],
            REG_SKILLS: [MessageHandler(filters.TEXT & ~filters.COMMAND, reg_skills)],
            REG_PORTFOLIO: [MessageHandler(filters.TEXT & ~filters.COMMAND, reg_portfolio)],
        },
        fallbacks=[]
    )

    post_job_handler = ConversationHandler(
        entry_points=[CommandHandler("postjob", post_job_start)],
        states={
            CLIENT_DISTRICT: [MessageHandler(filters.TEXT & ~filters.COMMAND, client_district)],
            CLIENT_TYPE: [MessageHandler(filters.TEXT & ~filters.COMMAND, client_type)],
            CLIENT_BUDGET: [MessageHandler(filters.TEXT & ~filters.COMMAND, client_budget)],
            CLIENT_DESC: [MessageHandler(filters.TEXT & ~filters.COMMAND, client_desc)],
        },
        fallbacks=[]
    )

    apply_handler = ConversationHandler(
        entry_points=[CommandHandler("apply", apply)],
        states={
            APPLY_PROPOSAL: [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_proposal)],
        },
        fallbacks=[]
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("approve", approve))
    app.add_handler(register_handler)
    app.add_handler(post_job_handler)
    app.add_handler(apply_handler)

    print("🚀 Marketplace Bot Running...")
    app.run_polling()

if __name__ == "__main__":
    main()