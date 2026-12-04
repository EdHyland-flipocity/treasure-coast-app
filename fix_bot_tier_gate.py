path = "bot.py"
with open(path, "r") as f:
    content = f.read()

# --- 1. Free-tier allowed filter codes, defined alongside LAND_USE_OPTIONS ---
old1 = '''CODE_TO_LANDUSE = {code: lu for code, lu, _ in LAND_USE_OPTIONS}'''
new1 = '''CODE_TO_LANDUSE = {code: lu for code, lu, _ in LAND_USE_OPTIONS}
FREE_TIER_YEAR_MIN = 2023
FREE_TIER_ALLOWED_CODES = {"all", "sf"}  # All Types + Single Family only'''
c = content.count(old1)
if c != 1:
    print("ABORT block1:", c); raise SystemExit(1)
content = content.replace(old1, new1)

# --- 2. build_keyboard becomes tier-aware ---
old2 = '''def build_keyboard(selected_code: str = "all") -> InlineKeyboardMarkup:
    buttons = []
    row = []
    for code, _, label in LAND_USE_OPTIONS:
        text = f"\\u2713 {label}" if code == selected_code else label
        row.append(InlineKeyboardButton(text, callback_data=f"lu:{code}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    return InlineKeyboardMarkup(buttons)'''

new2 = '''def build_keyboard(selected_code: str = "all", tier: str = "free") -> InlineKeyboardMarkup:
    options = LAND_USE_OPTIONS if tier != "free" else [
        opt for opt in LAND_USE_OPTIONS if opt[0] in FREE_TIER_ALLOWED_CODES
    ]
    buttons = []
    row = []
    for code, _, label in options:
        text = f"\\u2713 {label}" if code == selected_code else label
        row.append(InlineKeyboardButton(text, callback_data=f"lu:{code}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    if tier == "free":
        buttons.append([InlineKeyboardButton("\\ud83d\\udd13 Unlock full history & filters", callback_data="lu:upsell")])
    return InlineKeyboardMarkup(buttons)'''

c = content.count(old2)
if c != 1:
    print("ABORT block2:", c); raise SystemExit(1)
content = content.replace(old2, new2)

# --- 3. stlucie_report checks tier ---
old3 = '''async def stlucie_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    status_msg = await update.message.reply_text("Pulling live data, one moment...")
    try:
        chart_buf = await asyncio.to_thread(generate_price_cycle_chart, "")
        caption = await asyncio.to_thread(get_summary_caption, "", "All Types")
        await status_msg.delete()
        await update.message.reply_photo(
            photo=chart_buf,
            caption=caption,
            parse_mode="HTML",
            reply_markup=build_keyboard("all"),
        )
    except Exception as e:
        logger.exception("Failed to generate St. Lucie report")
        await status_msg.edit_text(f"Something went wrong generating that report: {e}")'''

new3 = '''async def stlucie_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tier = get_tier(update.effective_user.id)
    year_min = 2009 if tier != "free" else FREE_TIER_YEAR_MIN
    is_free = tier == "free"

    status_msg = await update.message.reply_text("Pulling live data, one moment...")
    try:
        chart_buf = await asyncio.to_thread(generate_price_cycle_chart, "", year_min)
        caption = await asyncio.to_thread(get_summary_caption, "", "All Types", year_min, is_free)
        await status_msg.delete()
        await update.message.reply_photo(
            photo=chart_buf,
            caption=caption,
            parse_mode="HTML",
            reply_markup=build_keyboard("all", tier),
        )
    except Exception as e:
        logger.exception("Failed to generate St. Lucie report")
        await status_msg.edit_text(f"Something went wrong generating that report: {e}")'''

c = content.count(old3)
if c != 1:
    print("ABORT block3:", c); raise SystemExit(1)
content = content.replace(old3, new3)

# --- 4. callback handler re-checks tier + handles the upsell button ---
old4 = '''async def handle_land_use_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    code = query.data.split(":", 1)[1] if ":" in query.data else "all"
    land_use = CODE_TO_LANDUSE.get(code, "")
    display_label = next((label for c, _, label in LAND_USE_OPTIONS if c == code), "All Types")

    await query.answer(text="Updating chart...")

    try:
        chart_buf = await asyncio.to_thread(generate_price_cycle_chart, land_use)
        caption = await asyncio.to_thread(get_summary_caption, land_use, display_label)
        await query.edit_message_media(
            media=InputMediaPhoto(media=chart_buf, caption=caption, parse_mode="HTML"),
            reply_markup=build_keyboard(code),
        )
    except Exception as e:
        logger.exception("Failed to update chart for filter %s", land_use)
        await query.answer(text="Something went wrong updating that filter.", show_alert=True)'''

new4 = '''async def handle_land_use_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    code = query.data.split(":", 1)[1] if ":" in query.data else "all"

    if code == "upsell":
        await query.answer(
            text="Use /supporter ($10/mo) or /founding ($25 lifetime) to unlock full history and all filters.",
            show_alert=True,
        )
        return

    tier = get_tier(query.from_user.id)

    # Defensive re-check: a free-tier user shouldn't be able to reach a
    # premium-only filter even if they somehow trigger the callback data
    # directly, since the displayed buttons are already limited but tier
    # could also have changed since the message was built.
    if tier == "free" and code not in FREE_TIER_ALLOWED_CODES:
        await query.answer(
            text="That filter needs Supporter or Founding access. Try /supporter or /founding.",
            show_alert=True,
        )
        return

    land_use = CODE_TO_LANDUSE.get(code, "")
    display_label = next((label for c, _, label in LAND_USE_OPTIONS if c == code), "All Types")
    year_min = 2009 if tier != "free" else FREE_TIER_YEAR_MIN
    is_free = tier == "free"

    await query.answer(text="Updating chart...")

    try:
        chart_buf = await asyncio.to_thread(generate_price_cycle_chart, land_use, year_min)
        caption = await asyncio.to_thread(get_summary_caption, land_use, display_label, year_min, is_free)
        await query.edit_message_media(
            media=InputMediaPhoto(media=chart_buf, caption=caption, parse_mode="HTML"),
            reply_markup=build_keyboard(code, tier),
        )
    except Exception as e:
        logger.exception("Failed to update chart for filter %s", land_use)
        await query.answer(text="Something went wrong updating that filter.", show_alert=True)'''

c = content.count(old4)
if c != 1:
    print("ABORT block4:", c); raise SystemExit(1)
content = content.replace(old4, new4)

with open(path, "w") as f:
    f.write(content)
print("bot.py fully updated with tier gating.")
