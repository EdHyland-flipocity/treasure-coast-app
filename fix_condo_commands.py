path = "bot.py"
with open(path, "r") as f:
    content = f.read()

errors = []

old1 = "import flip_charts"
new1 = "import flip_charts\nimport condo_lookup"
c1 = content.count(old1)
errors.append(("import", c1))
if c1 == 1:
    content = content.replace(old1, new1)

old2 = '''    app.add_handler(CommandHandler("flipbuyer", flip_buyer_lookup))
    app.add_handler(CallbackQueryHandler(handle_land_use_callback, pattern=r"^lu:"))'''
new2 = '''    app.add_handler(CommandHandler("flipbuyer", flip_buyer_lookup))
    app.add_handler(CommandHandler("condo", lambda u,c: condo_search(u,c,None)))
    app.add_handler(CommandHandler("condomartin", lambda u,c: condo_search(u,c,"Martin")))
    app.add_handler(CommandHandler("condostlucie", lambda u,c: condo_search(u,c,"St. Lucie")))
    app.add_handler(CallbackQueryHandler(handle_condo_pick_callback, pattern=r"^condopick:"))
    app.add_handler(CallbackQueryHandler(handle_land_use_callback, pattern=r"^lu:"))'''
c2 = content.count(old2)
errors.append(("handler registration", c2))
if c2 == 1:
    content = content.replace(old2, new2)

old3 = '''            await update.message.reply_text(msg, parse_mode="HTML")
    except Exception as e:
        logger.exception("Failed to look up flip buyer %s", query)
        await update.message.reply_text(f"Something went wrong: {e}")
def main():'''
new3 = '''            await update.message.reply_text(msg, parse_mode="HTML")
    except Exception as e:
        logger.exception("Failed to look up flip buyer %s", query)
        await update.message.reply_text(f"Something went wrong: {e}")


async def condo_search(update: Update, context: ContextTypes.DEFAULT_TYPE, county_filter):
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
        # Multiple matches -- store in user_data (callback_data can't hold
        # full building names/addresses within Telegram's 64-byte limit)
        context.user_data["condo_search_results"] = results
        buttons = [
            [InlineKeyboardButton(f"{r['name']} ({r['county']}, {r['unit_count']}u)", callback_data=f"condopick:{i}")]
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
    print("\nbot.py WRITTEN successfully with condo lookup commands.")
else:
    print("\nABORTED - not all blocks matched exactly once. No changes written.")
