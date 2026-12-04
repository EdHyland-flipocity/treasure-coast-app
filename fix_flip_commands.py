path = "bot.py"
with open(path, "r") as f:
    content = f.read()

errors = []

# --- 1. Import flip_charts alongside martin_charts ---
old1 = "import martin_charts"
new1 = "import martin_charts\nimport flip_charts"
c1 = content.count(old1)
errors.append(("import", c1))
if c1 == 1:
    content = content.replace(old1, new1)

# --- 2. Add the three flip commands, inserted before handler registration ---
old2 = '''    app.add_handler(CommandHandler("martinfullreport", martin_full_report))
    app.add_handler(CallbackQueryHandler(handle_land_use_callback, pattern=r"^lu:"))
    app.add_handler(CallbackQueryHandler(handle_martin_land_use_callback, pattern=r"^mlu:"))'''

new2 = '''    app.add_handler(CommandHandler("martinfullreport", martin_full_report))
    app.add_handler(CommandHandler("flipvelocity", flip_velocity_report))
    app.add_handler(CommandHandler("topflippers", top_flippers_report))
    app.add_handler(CommandHandler("flipbuyer", flip_buyer_lookup))
    app.add_handler(CallbackQueryHandler(handle_land_use_callback, pattern=r"^lu:"))
    app.add_handler(CallbackQueryHandler(handle_martin_land_use_callback, pattern=r"^mlu:"))'''

c2 = content.count(old2)
errors.append(("handler registration", c2))
if c2 == 1:
    content = content.replace(old2, new2)

# --- 3. Define the actual command functions, right before def main(): ---
old3 = "def main():"
new3 = '''async def flip_velocity_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tier = get_tier(update.effective_user.id)
    if tier == "free":
        await update.message.reply_text(PREMIUM_PAYWALL_MSG)
        return
    status_msg = await update.message.reply_text("Pulling flip velocity data, one moment...")
    try:
        chart_buf = await asyncio.to_thread(flip_charts.generate_flip_stats_chart)
        caption = await asyncio.to_thread(flip_charts.get_flip_summary_caption)
        await status_msg.delete()
        await update.message.reply_photo(photo=chart_buf, caption=caption, parse_mode="HTML")
    except Exception as e:
        logger.exception("Failed to generate flip velocity report")
        await status_msg.edit_text(f"Something went wrong generating that report: {e}")


async def top_flippers_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tier = get_tier(update.effective_user.id)
    if tier == "free":
        await update.message.reply_text(PREMIUM_PAYWALL_MSG)
        return
    try:
        msg = await asyncio.to_thread(flip_charts.get_top_flippers_message)
        await update.message.reply_text(msg, parse_mode="HTML")
    except Exception as e:
        logger.exception("Failed to generate top flippers report")
        await update.message.reply_text(f"Something went wrong: {e}")


async def flip_buyer_lookup(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tier = get_tier(update.effective_user.id)
    if tier == "free":
        await update.message.reply_text(PREMIUM_PAYWALL_MSG)
        return
    if not context.args:
        await update.message.reply_text(
            "Usage: /flipbuyer <name>\\nExample: /flipbuyer SMITH"
        )
        return
    query = " ".join(context.args)
    try:
        status, data = await asyncio.to_thread(flip_charts.search_flip_buyer, query)
        if status == "none":
            await update.message.reply_text(f"No flip buyers found matching \\"{query}\\".")
        elif status == "ambiguous":
            names = "\\n".join(f"\\u2022 {n}" for n in data)
            await update.message.reply_text(
                f"Multiple buyers match \\"{query}\\" \\u2014 try a more specific name:\\n\\n{names}"
            )
        else:
            msg = flip_charts.format_buyer_lookup_message(data["buyer"], data["summary"], data["flips"])
            await update.message.reply_text(msg, parse_mode="HTML")
    except Exception as e:
        logger.exception("Failed to look up flip buyer %s", query)
        await update.message.reply_text(f"Something went wrong: {e}")


def main():'''

c3 = content.count(old3)
errors.append(("function definitions", c3))
if c3 == 1:
    content = content.replace(old3, new3)

print("Match results:")
for label, count in errors:
    print(f"  [{label}] found {count} match(es)")

if all(count == 1 for _, count in errors):
    with open(path, "w") as f:
        f.write(content)
    print("\nbot.py WRITTEN successfully with flip velocity commands.")
else:
    print("\nABORTED - not all blocks matched exactly once. No changes written.")
