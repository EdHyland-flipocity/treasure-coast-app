# --- subscribers.py ---
path1 = "subscribers.py"
with open(path1, "r") as f:
    c1 = f.read()

old1 = "from datetime import datetime, timedelta\nfrom db import get_connection"
new1 = '''import os
from datetime import datetime, timedelta
from db import get_connection


def _admin_ids() -> set:
    raw = os.getenv("ADMIN_TELEGRAM_USER_IDS", "")
    return {int(x.strip()) for x in raw.split(",") if x.strip().isdigit()}


def is_admin(telegram_user_id: int) -> bool:
    return telegram_user_id in _admin_ids()'''

cnt1 = c1.count(old1)
print(f"subscribers.py block 1: found {cnt1} match(es)")
if cnt1 == 1:
    c1 = c1.replace(old1, new1)

old2 = '''def get_tier(telegram_user_id: int) -> str:
    """Returns 'founding', 'supporter', or 'free'. Founding never expires;
    supporter checks the tracked expiry as a safety net against silently
    failed renewals."""
    sub = get_subscriber(telegram_user_id)'''
new2 = '''def get_tier(telegram_user_id: int) -> str:
    """Returns 'admin', 'founding', 'supporter', or 'free'."""
    if is_admin(telegram_user_id):
        return "admin"
    sub = get_subscriber(telegram_user_id)'''

cnt2 = c1.count(old2)
print(f"subscribers.py block 2: found {cnt2} match(es)")
if cnt2 == 1:
    c1 = c1.replace(old2, new2)

if cnt1 == 1 and cnt2 == 1:
    with open(path1, "w") as f:
        f.write(c1)
    print("subscribers.py WRITTEN.")
else:
    print("subscribers.py NOT written -- fix mismatches above first.")

print()

# --- bot.py ---
path2 = "bot.py"
with open(path2, "r") as f:
    c2 = f.read()

old3 = '''async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tier = get_tier(update.effective_user.id)
    labels = {"free": "Free", "supporter": "Supporter ($10/mo)", "founding": "Founding Supporter (lifetime)"}
    await update.message.reply_text(f"Your current tier: {labels.get(tier, 'Free')}")'''
new3 = '''async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tier = get_tier(update.effective_user.id)
    labels = {
        "free": "Free", "supporter": "Supporter ($10/mo)",
        "founding": "Founding Supporter (lifetime)", "admin": "Admin (full access)",
    }
    await update.message.reply_text(f"Your current tier: {labels.get(tier, 'Free')}")


async def whoami(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    await update.message.reply_text(
        f"Your Telegram numeric user ID is: {user.id}\\n\\n"
        f"Add this to ADMIN_TELEGRAM_USER_IDS in .env to grant admin access."
    )'''

cnt3 = c2.count(old3)
print(f"bot.py block 1 (status/whoami): found {cnt3} match(es)")
if cnt3 == 1:
    c2 = c2.replace(old3, new3)

# Find the command handler registration section to add whoami
old4 = '    app.add_handler(CommandHandler("status", status))'
new4 = '    app.add_handler(CommandHandler("status", status))\n    app.add_handler(CommandHandler("whoami", whoami))'

cnt4 = c2.count(old4)
print(f"bot.py block 2 (handler registration): found {cnt4} match(es)")
if cnt4 == 1:
    c2 = c2.replace(old4, new4)

if cnt3 == 1 and cnt4 == 1:
    with open(path2, "w") as f:
        f.write(c2)
    print("bot.py WRITTEN.")
else:
    print("bot.py NOT written -- fix mismatches above first.")
