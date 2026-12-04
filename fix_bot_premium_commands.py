path = "bot.py"
with open(path, "r") as f:
    content = f.read()

# --- 1. Import the new chart functions ---
old1 = "from charts import generate_price_cycle_chart, get_summary_caption"
new1 = """from charts import (
    generate_price_cycle_chart, get_summary_caption,
    generate_stress_chart, generate_tier_shift_chart, generate_jurisdiction_chart,
    generate_vintage_chart, generate_liquidity_chart, get_grantors_message,
)"""
c = content.count(old1)
if c != 1:
    print("ABORT import:", c); raise SystemExit(1)
content = content.replace(old1, new1)

# --- 2. Add a reusable paywall + premium chart command helper, plus
#         each new command, right before the "def main():" line ---
old2 = "def main():"
new2 = '''PREMIUM_PAYWALL_MSG = (
    "This report is available to Supporters and Founding Supporters.\\n\\n"
    "/supporter \\u2014 $10/mo, renews automatically\\n"
    "/founding \\u2014 $25 one-time, lifetime access"
)


async def send_premium_chart(update: Update, generator_fn, label: str):
    tier = get_tier(update.effective_user.id)
    if tier == "free":
        await update.message.reply_text(PREMIUM_PAYWALL_MSG)
        return
    status_msg = await update.message.reply_text(f"Pulling {label} data, one moment...")
    try:
        chart_buf = await asyncio.to_thread(generator_fn)
        await status_msg.delete()
        await update.message.reply_photo(photo=chart_buf)
    except Exception as e:
        logger.exception("Failed to generate %s chart", label)
        await status_msg.edit_text(f"Something went wrong generating that report: {e}")


async def stress_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await send_premium_chart(update, generate_stress_chart, "stress index")


async def tiershift_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await send_premium_chart(update, generate_tier_shift_chart, "price tier shift")


async def jurisdictions_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await send_premium_chart(update, generate_jurisdiction_chart, "jurisdiction")


async def vintage_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await send_premium_chart(update, generate_vintage_chart, "building vintage")


async def liquidity_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await send_premium_chart(update, generate_liquidity_chart, "liquidity")


async def grantors_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tier = get_tier(update.effective_user.id)
    if tier == "free":
        await update.message.reply_text(PREMIUM_PAYWALL_MSG)
        return
    try:
        msg = await asyncio.to_thread(get_grantors_message)
        await update.message.reply_text(msg, parse_mode="HTML")
    except Exception as e:
        logger.exception("Failed to generate grantors report")
        await update.message.reply_text(f"Something went wrong: {e}")


async def full_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Sends every premium chart as one album, plus the grantors list --
    the 'give me everything' convenience command for paying subscribers."""
    tier = get_tier(update.effective_user.id)
    if tier == "free":
        await update.message.reply_text(PREMIUM_PAYWALL_MSG)
        return
    status_msg = await update.message.reply_text("Building your full report, this takes a moment...")
    try:
        price_chart = await asyncio.to_thread(generate_price_cycle_chart, "", 2009)
        stress_chart = await asyncio.to_thread(generate_stress_chart)
        tier_chart = await asyncio.to_thread(generate_tier_shift_chart)
        juris_chart = await asyncio.to_thread(generate_jurisdiction_chart)
        vintage_chart = await asyncio.to_thread(generate_vintage_chart)
        liq_chart = await asyncio.to_thread(generate_liquidity_chart)

        media = [
            InputMediaPhoto(price_chart, caption="Market Cycle (2009-2025)"),
            InputMediaPhoto(stress_chart, caption="Market Stress Index"),
            InputMediaPhoto(tier_chart, caption="Price Tier Shift"),
            InputMediaPhoto(juris_chart, caption="Sub-Market by Jurisdiction"),
            InputMediaPhoto(vintage_chart, caption="Housing Stock Vintage"),
            InputMediaPhoto(liq_chart, caption="The Liquidity Clock"),
        ]
        await status_msg.delete()
        await update.message.reply_media_group(media=media)
        grantors_msg = await asyncio.to_thread(get_grantors_message)
        await update.message.reply_text(grantors_msg, parse_mode="HTML")
    except Exception as e:
        logger.exception("Failed to build full report")
        await status_msg.edit_text(f"Something went wrong building the full report: {e}")


def main():'''

c = content.count(old2)
if c != 1:
    print("ABORT block2:", c); raise SystemExit(1)
content = content.replace(old2, new2)

# --- 3. Register the new command handlers, and update /start's help text ---
old3 = '''    app.add_handler(CommandHandler("founding", founding_invoice))'''
new3 = '''    app.add_handler(CommandHandler("founding", founding_invoice))
    app.add_handler(CommandHandler("stress", stress_report))
    app.add_handler(CommandHandler("tiershift", tiershift_report))
    app.add_handler(CommandHandler("jurisdictions", jurisdictions_report))
    app.add_handler(CommandHandler("vintage", vintage_report))
    app.add_handler(CommandHandler("liquidity", liquidity_report))
    app.add_handler(CommandHandler("grantors", grantors_report))
    app.add_handler(CommandHandler("fullreport", full_report))'''
c = content.count(old3)
if c != 1:
    print("ABORT block3:", c); raise SystemExit(1)
content = content.replace(old3, new3)

old4 = '''async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Flipocity Analytics bot is alive.\\n\\n"
        "/stlucie - St. Lucie County market cycle report (free)\\n"
        "/supporter - $10/mo, unlocks full reports (recurring)\\n"
        "/founding - $25 one-time, lifetime supporter access\\n"
        "/status - check your current tier"
    )'''
new4 = '''async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Flipocity Analytics bot is alive.\\n\\n"
        "<b>Free</b>\\n"
        "/stlucie - market cycle (last 3 years, limited filters)\\n\\n"
        "<b>Supporter / Founding</b>\\n"
        "/stlucie - full 2009-2025 history, all filters\\n"
        "/stress - market stress index\\n"
        "/tiershift - price tier distribution\\n"
        "/jurisdictions - sub-market by city\\n"
        "/vintage - housing stock age profile\\n"
        "/liquidity - resale hold-time trends\\n"
        "/grantors - top sellers/developers\\n"
        "/fullreport - everything in one go\\n\\n"
        "<b>Get access</b>\\n"
        "/supporter - $10/mo, renews automatically\\n"
        "/founding - $25 one-time, lifetime\\n"
        "/status - check your current tier",
        parse_mode="HTML",
    )'''
c = content.count(old4)
if c != 1:
    print("ABORT block4:", c); raise SystemExit(1)
content = content.replace(old4, new4)

with open(path, "w") as f:
    f.write(content)
print("bot.py fully updated with 6 premium commands + /fullreport.")
