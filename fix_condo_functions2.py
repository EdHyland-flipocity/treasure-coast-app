path = "bot.py"
with open(path, "r") as f:
    content = f.read()

anchor = "def main():"
count = content.count(anchor)
print(f"Anchor 'def main():' found {count} time(s)")

if count != 1:
    print("ABORTED - anchor not unique, no changes written.")
else:
    new_functions = '''async def condo_search(update: Update, context: ContextTypes.DEFAULT_TYPE, county_filter):
    tier = get_tier(update.effective_user.id)
    if tier == "free":
        await update.message.reply_text(PREMIUM_PAYWALL_MSG)
        return
    if not context.args:
        scope = county_filter or "Martin + St. Lucie"
        await update.message.reply_text(f"Usage: /condo <building name>\\nSearching: {scope}")
        return
    query = " ".join(context.args)
    try:
        results = await asyncio.to_thread(condo_lookup.search_condo_buildings, query, county_filter)
        if not results:
            await update.message.reply_text(f"No condo buildings found matching \\"{query}\\".")
            return
        if len(results) == 1:
            await _send_condo_detail(update.message, results[0])
            return
        context.user_data["condo_search_results"] = results
        buttons = [
            [InlineKeyboardButton(f"{r[\\'name\\']} ({r[\\'county\\']}, {r[\\'unit_count\\']}u)", callback_data=f"condopick:{i}")]
            for i, r in enumerate(results)
        ]
        await update.message.reply_text(
            f"Found {len(results)} matches for \\"{query}\\" \\u2014 pick one:",
            reply_markup=InlineKeyboardMarkup(buttons),
        )
    except Exception as e:
        logger.exception("Condo search failed for %s", query)
        await update.message.reply_text(f"Something went wrong: {e}")


async def handle_condo_pick_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    try:
        idx = int(query.data.split(":", 1)[1])
        results = context.user_data.get("condo_search_results", [])
        if idx >= len(results):
            await query.edit_message_text("That selection expired -- please search again.")
            return
        await _send_condo_detail(query.message, results[idx], is_edit=True)
    except Exception as e:
        logger.exception("Condo pick callback failed")
        await query.answer(text="Something went wrong.", show_alert=True)


async def _send_condo_detail(message, building: dict, is_edit: bool = False):
    detail = await asyncio.to_thread(
        condo_lookup.get_condo_building_detail, building["name"], building["county"], building["address"]
    )
    text = condo_lookup.format_building_message(detail)
    if is_edit:
        await message.edit_text(text, parse_mode="HTML")
    else:
        await message.reply_text(text, parse_mode="HTML")


'''
    content = content.replace(anchor, new_functions + anchor, 1)
    with open(path, "w") as f:
        f.write(content)
    print("bot.py WRITTEN successfully -- functions inserted before def main().")
