"""
ADDITIONS TO bot.py
====================
Insert this whole block right after _send_condo_detail() (around line 632,
before def main()). It's fully additive — it does NOT touch condo_search,
condo_search_all/martin/stlucie, handle_condo_pick_callback, or
_send_condo_detail. Each new feature gets its own search entry point,
its own callback_data prefix, and its own user_data key, so nothing here
can collide with or break the already-tested /condo flow.

Also add near the top of bot.py, alongside your other imports:
    (nothing extra needed — condo_lookup already exposes the new functions
    once you've appended condo_lookup_additions.py to condo_lookup.py)
"""

# ---------------------------------------------------------------------------
# Generic paywalled search-and-disambiguate, parameterized by mode.
# Mirrors condo_search's shape exactly.
# ---------------------------------------------------------------------------

FEATURE_LABELS = {
    "radar": ("Motivated Seller Radar", "/sellerradar"),
    "matchmaker": ("Condo Matchmaker", "/matchmaker"),
    "portfolio": ("Owner Portfolio", "/portfolio"),
    "newowners": ("New Owner Alerts", "/newowners"),
}


async def _entity_search(update: Update, context: ContextTypes.DEFAULT_TYPE, county_filter, mode: str):
    tier = get_tier(update.effective_user.id)
    if tier == "free":
        await update.message.reply_text(PREMIUM_PAYWALL_MSG)
        return
    label, cmd = FEATURE_LABELS[mode]
    if not context.args:
        scope = county_filter or "Martin + St. Lucie"
        await update.message.reply_text(f"Usage: {cmd} <building name>\nSearching: {scope}")
        return
    query = " ".join(context.args)
    try:
        results = await asyncio.to_thread(condo_lookup.search_condo_buildings, query, county_filter)
        if not results:
            await update.message.reply_text(f"No condo buildings found matching \"{query}\".")
            return
        if len(results) == 1:
            await _send_entity_detail(update.message, results[0], mode)
            return
        context.user_data[f"{mode}_search_results"] = results
        buttons = [
            [InlineKeyboardButton(f"{r['address']} ({r['unit_count']}u)", callback_data=f"{mode}pick:{i}")]
            for i, r in enumerate(results)
        ]
        await update.message.reply_text(
            f"Found {len(results)} matches for \"{query}\" \u2014 pick one:",
            reply_markup=InlineKeyboardMarkup(buttons),
        )
    except Exception as e:
        logger.exception("%s search failed for %s", label, query)
        await update.message.reply_text(f"Something went wrong: {e}")


async def _send_entity_detail(message, building: dict, mode: str, is_edit: bool = False):
    name, county, address = building["name"], building["county"], building["address"]

    if mode == "radar":
        sellers = await asyncio.to_thread(condo_lookup.get_motivated_sellers, name, county)
        text = condo_lookup.format_radar_message(name, address, county, sellers)
    elif mode == "matchmaker":
        sellers, total_buyers = await asyncio.to_thread(condo_lookup.get_condo_matches, name, county)
        text = condo_lookup.format_matchmaker_message(name, address, county, sellers, total_buyers)
    elif mode == "portfolio":
        portfolio = await asyncio.to_thread(condo_lookup.get_owner_portfolio, name, county)
        text = condo_lookup.format_portfolio_message(name, address, county, portfolio)
    elif mode == "newowners":
        rows, days = await asyncio.to_thread(condo_lookup.get_new_owners, name, county, 90)
        text = condo_lookup.format_new_owners_message(name, address, county, rows, days)
    else:
        raise ValueError(f"Unknown mode: {mode}")

    # Text-only (no chart) -- these are tables/lists, not chartable series.
    if is_edit:
        await message.edit_text(text, parse_mode="HTML")
    else:
        await message.reply_text(text, parse_mode="HTML")


async def _handle_entity_pick_callback(update: Update, context: ContextTypes.DEFAULT_TYPE, mode: str):
    query = update.callback_query
    await query.answer()
    try:
        idx = int(query.data.split(":", 1)[1])
        results = context.user_data.get(f"{mode}_search_results", [])
        if idx >= len(results):
            await query.edit_message_text("That selection expired -- please search again.")
            return
        await _send_entity_detail(query.message, results[idx], mode, is_edit=True)
    except Exception as e:
        logger.exception("%s pick callback failed", mode)
        await query.answer(text="Something went wrong.", show_alert=True)


# ---------------------------------------------------------------------------
# Motivated Seller Radar commands
# ---------------------------------------------------------------------------

async def sellerradar_all(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _entity_search(update, context, None, "radar")

async def sellerradar_martin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _entity_search(update, context, "Martin", "radar")

async def sellerradar_stlucie(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _entity_search(update, context, "St. Lucie", "radar")

async def handle_radar_pick_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _handle_entity_pick_callback(update, context, "radar")


# ---------------------------------------------------------------------------
# Condo Matchmaker commands
# ---------------------------------------------------------------------------

async def matchmaker_all(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _entity_search(update, context, None, "matchmaker")

async def matchmaker_martin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _entity_search(update, context, "Martin", "matchmaker")

async def matchmaker_stlucie(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _entity_search(update, context, "St. Lucie", "matchmaker")

async def handle_matchmaker_pick_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _handle_entity_pick_callback(update, context, "matchmaker")


# ---------------------------------------------------------------------------
# Owner Portfolio commands
# ---------------------------------------------------------------------------

async def portfolio_all(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _entity_search(update, context, None, "portfolio")

async def portfolio_martin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _entity_search(update, context, "Martin", "portfolio")

async def portfolio_stlucie(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _entity_search(update, context, "St. Lucie", "portfolio")

async def handle_portfolio_pick_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _handle_entity_pick_callback(update, context, "portfolio")


# ---------------------------------------------------------------------------
# New Owner Alerts commands
# ---------------------------------------------------------------------------

async def newowners_all(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _entity_search(update, context, None, "newowners")

async def newowners_martin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _entity_search(update, context, "Martin", "newowners")

async def newowners_stlucie(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _entity_search(update, context, "St. Lucie", "newowners")

async def handle_newowners_pick_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _handle_entity_pick_callback(update, context, "newowners")


"""
REGISTRATIONS -- add inside main(), near your existing condo registrations
(app.add_handler(CommandHandler("condo", condo_search_all)) etc. at
lines 663-665). Also add the CallbackQueryHandler lines wherever your
existing handle_condo_pick_callback is registered -- I don't have that
line from what you've pasted, so find it with:

    grep -n "CallbackQueryHandler" bot.py

and add these alongside it, using distinct patterns so they don't
intercept each other's callbacks:
"""

REGISTRATION_SNIPPET = '''
    # Motivated Seller Radar
    app.add_handler(CommandHandler("sellerradar", sellerradar_all))
    app.add_handler(CommandHandler("sellerradarmartin", sellerradar_martin))
    app.add_handler(CommandHandler("sellerradarstlucie", sellerradar_stlucie))
    app.add_handler(CallbackQueryHandler(handle_radar_pick_callback, pattern="^radarpick:"))

    # Condo Matchmaker
    app.add_handler(CommandHandler("matchmaker", matchmaker_all))
    app.add_handler(CommandHandler("matchmakermartin", matchmaker_martin))
    app.add_handler(CommandHandler("matchmakerstlucie", matchmaker_stlucie))
    app.add_handler(CallbackQueryHandler(handle_matchmaker_pick_callback, pattern="^matchmakerpick:"))

    # Owner Portfolio
    app.add_handler(CommandHandler("portfolio", portfolio_all))
    app.add_handler(CommandHandler("portfoliomartin", portfolio_martin))
    app.add_handler(CommandHandler("portfoliostlucie", portfolio_stlucie))
    app.add_handler(CallbackQueryHandler(handle_portfolio_pick_callback, pattern="^portfoliopick:"))

    # New Owner Alerts
    app.add_handler(CommandHandler("newowners", newowners_all))
    app.add_handler(CommandHandler("newownersmartin", newowners_martin))
    app.add_handler(CommandHandler("newownersstlucie", newowners_stlucie))
    app.add_handler(CallbackQueryHandler(handle_newowners_pick_callback, pattern="^newownerspick:"))
'''
