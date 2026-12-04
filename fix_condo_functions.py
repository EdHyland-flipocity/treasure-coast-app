path = "bot.py"
with open(path, "r") as f:
    content = f.read()

old = '''        else:
            msg = flip_charts.format_buyer_lookup_message(data["buyer"], data["summary"], data["flips"])
            await update.message.reply_text(msg, parse_mode="HTML")
    except Exception as e:
        logger.exception("Failed to look up flip buyer %s", query)
        await update.message.reply_text(f"Something went wrong: {e}")
def main():'''

new = '''        else:
            msg = flip_charts.format_buyer_lookup_message(data["buyer"], data["summary"], data["flips"])
            await update.message.reply_text(msg, parse_mode="HTML")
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

count = content.count(old)
print(f"Match count: {count}")
if count == 1:
    content = content.replace(old, new)
    with open(path, "w") as f:
        f.write(content)
    print("bot.py WRITTEN successfully with condo lookup functions.")
else:
    print("ABORTED - no changes written.")
