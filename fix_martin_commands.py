path = "bot.py"
with open(path, "r") as f:
    content = f.read()

errors = []

# --- 1. Import block: add martin_charts imports ---
old1 = '''from charts import (
    generate_price_cycle_chart, get_summary_caption,
    generate_stress_chart, generate_tier_shift_chart, generate_jurisdiction_chart,
    generate_vintage_chart, generate_liquidity_chart, get_grantors_message,
)
from subscribers import upsert_subscriber, get_tier'''
new1 = '''from charts import (
    generate_price_cycle_chart, get_summary_caption,
    generate_stress_chart, generate_tier_shift_chart, generate_jurisdiction_chart,
    generate_vintage_chart, generate_liquidity_chart, get_grantors_message,
)
import martin_charts
from subscribers import upsert_subscriber, get_tier'''
c1 = content.count(old1)
errors.append(("import block", c1))
if c1 == 1:
    content = content.replace(old1, new1)

# --- 2. Land use options: add Martin's, keyed separately ---
old2 = '''LAND_USE_OPTIONS = [
    ("all",    "",                 "All Types"),
    ("sf",     "Single Family",    "Single Family"),
    ("sftown", "SingleFam TH",     "Townhome"),
    ("condo",  "Condo",            "Condo"),
    ("mobile", "Mobile Homes",     "Mobile Home"),
    ("vacres", "Vac Residential",  "Vacant Res."),
    ("mf10",   "M-F < 10U",        "Multi-Family"),
]
CODE_TO_LANDUSE = {code: lu for code, lu, _ in LAND_USE_OPTIONS}
FREE_TIER_YEAR_MIN = 2023
FREE_TIER_ALLOWED_CODES = {"all", "sf"}  # All Types + Single Family only'''

new2 = '''LAND_USE_OPTIONS = [
    ("all",    "",                 "All Types"),
    ("sf",     "Single Family",    "Single Family"),
    ("sftown", "SingleFam TH",     "Townhome"),
    ("condo",  "Condo",            "Condo"),
    ("mobile", "Mobile Homes",     "Mobile Home"),
    ("vacres", "Vac Residential",  "Vacant Res."),
    ("mf10",   "M-F < 10U",        "Multi-Family"),
]
CODE_TO_LANDUSE = {code: lu for code, lu, _ in LAND_USE_OPTIONS}
FREE_TIER_YEAR_MIN = 2023
FREE_TIER_ALLOWED_CODES = {"all", "sf"}  # All Types + Single Family only

MARTIN_LAND_USE_OPTIONS = [
    ("all",       "",                                       "All Types"),
    ("sf",        "0100 Single Family",                      "Single Family"),
    ("condo",     "0400 Residential Condo",                  "Condo"),
    ("vacacre",   "9900 Vacant Acreage",                     "Vacant Acreage"),
    ("vacres",    "0000 Vacant Residential",                 "Vacant Res."),
    ("townhome",  "0130 Townhomes - 2 Story Attached",       "Townhome"),
    ("mobile",    "0200 Mobile/Modular/Manufactured Home",   "Mobile Home"),
    ("sfattach",  "0120 Single Family - Attached",           "SF Attached"),
    ("coop",      "0500 Cooperative",                        "Cooperative"),
    ("duplex",    "0800 Duplex",                              "Duplex"),
]
MARTIN_CODE_TO_LANDUSE = {code: lu for code, lu, _ in MARTIN_LAND_USE_OPTIONS}
MARTIN_FREE_TIER_YEAR_MIN = 2023
MARTIN_FREE_TIER_ALLOWED_CODES = {"all", "sf"}


def build_martin_keyboard(selected_code: str = "all", tier: str = "free") -> InlineKeyboardMarkup:
    options = MARTIN_LAND_USE_OPTIONS if tier != "free" else [
        opt for opt in MARTIN_LAND_USE_OPTIONS if opt[0] in MARTIN_FREE_TIER_ALLOWED_CODES
    ]
    buttons = []
    row = []
    for code, _, label in options:
        text = f"\\u2713 {label}" if code == selected_code else label
        row.append(InlineKeyboardButton(text, callback_data=f"mlu:{code}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    if tier == "free":
        buttons.append([InlineKeyboardButton("\\ud83d\\udd13 Unlock full history & filters", callback_data="mlu:upsell")])
    return InlineKeyboardMarkup(buttons)


async def martin_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tier = get_tier(update.effective_user.id)
    year_min = 1997 if tier != "free" else MARTIN_FREE_TIER_YEAR_MIN
    is_free = tier == "free"

    status_msg = await update.message.reply_text("Pulling live Martin County data, one moment...")
    try:
        chart_buf = await asyncio.to_thread(martin_charts.generate_price_cycle_chart, "", year_min)
        caption = await asyncio.to_thread(martin_charts.get_summary_caption, "", "All Types", year_min, is_free)
        await status_msg.delete()
        await update.message.reply_photo(
            photo=chart_buf, caption=caption, parse_mode="HTML",
            reply_markup=build_martin_keyboard("all", tier),
        )
    except Exception as e:
        logger.exception("Failed to generate Martin report")
        await status_msg.edit_text(f"Something went wrong generating that report: {e}")


async def handle_martin_land_use_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    code = query.data.split(":", 1)[1] if ":" in query.data else "all"

    if code == "upsell":
        await query.answer(
            text="Use /supporter ($10/mo) or /founding ($25 lifetime) to unlock full history and all filters.",
            show_alert=True,
        )
        return

    tier = get_tier(query.from_user.id)
    if tier == "free" and code not in MARTIN_FREE_TIER_ALLOWED_CODES:
        await query.answer(
            text="That filter needs Supporter or Founding access. Try /supporter or /founding.",
            show_alert=True,
        )
        return

    land_use = MARTIN_CODE_TO_LANDUSE.get(code, "")
    display_label = next((label for c, _, label in MARTIN_LAND_USE_OPTIONS if c == code), "All Types")
    year_min = 1997 if tier != "free" else MARTIN_FREE_TIER_YEAR_MIN
    is_free = tier == "free"

    await query.answer(text="Updating chart...")
    try:
        chart_buf = await asyncio.to_thread(martin_charts.generate_price_cycle_chart, land_use, year_min)
        caption = await asyncio.to_thread(martin_charts.get_summary_caption, land_use, display_label, year_min, is_free)
        await query.edit_message_media(
            media=InputMediaPhoto(media=chart_buf, caption=caption, parse_mode="HTML"),
            reply_markup=build_martin_keyboard(code, tier),
        )
    except Exception as e:
        logger.exception("Failed to update Martin chart for filter %s", land_use)
        await query.answer(text="Something went wrong updating that filter.", show_alert=True)


async def martin_stress_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await send_premium_chart(update, martin_charts.generate_stress_chart, "Martin stress index")


async def martin_tiershift_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await send_premium_chart(update, martin_charts.generate_tier_shift_chart, "Martin price tier shift")


async def martin_jurisdictions_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await send_premium_chart(update, martin_charts.generate_jurisdiction_chart, "Martin jurisdiction")


async def martin_cra_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await send_premium_chart(update, martin_charts.generate_cra_chart, "Martin CRA district history")


async def martin_vintage_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await send_premium_chart(update, martin_charts.generate_vintage_chart, "Martin building vintage")


async def martin_liquidity_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await send_premium_chart(update, martin_charts.generate_liquidity_chart, "Martin liquidity")


async def martin_grantors_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tier = get_tier(update.effective_user.id)
    if tier == "free":
        await update.message.reply_text(PREMIUM_PAYWALL_MSG)
        return
    try:
        msg = await asyncio.to_thread(martin_charts.get_grantors_message)
        await update.message.reply_text(msg, parse_mode="HTML")
    except Exception as e:
        logger.exception("Failed to generate Martin grantors report")
        await update.message.reply_text(f"Something went wrong: {e}")


async def martin_full_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tier = get_tier(update.effective_user.id)
    if tier == "free":
        await update.message.reply_text(PREMIUM_PAYWALL_MSG)
        return
    status_msg = await update.message.reply_text("Building your full Martin County report, this takes a moment...")
    try:
        price_chart = await asyncio.to_thread(martin_charts.generate_price_cycle_chart, "", 1997)
        stress_chart = await asyncio.to_thread(martin_charts.generate_stress_chart)
        tier_chart = await asyncio.to_thread(martin_charts.generate_tier_shift_chart)
        juris_chart = await asyncio.to_thread(martin_charts.generate_jurisdiction_chart)
        cra_chart = await asyncio.to_thread(martin_charts.generate_cra_chart)
        vintage_chart = await asyncio.to_thread(martin_charts.generate_vintage_chart)
        liq_chart = await asyncio.to_thread(martin_charts.generate_liquidity_chart)

        media = [
            InputMediaPhoto(price_chart, caption="Market Cycle (1997-2025)"),
            InputMediaPhoto(stress_chart, caption="Market Stress Index"),
            InputMediaPhoto(tier_chart, caption="Price Tier Shift"),
            InputMediaPhoto(juris_chart, caption="Sub-Market by Jurisdiction"),
            InputMediaPhoto(cra_chart, caption="CRA District History"),
            InputMediaPhoto(vintage_chart, caption="Housing Stock Vintage"),
            InputMediaPhoto(liq_chart, caption="The Liquidity Clock"),
        ]
        await status_msg.delete()
        await update.message.reply_media_group(media=media)
        grantors_msg = await asyncio.to_thread(martin_charts.get_grantors_message)
        await update.message.reply_text(grantors_msg, parse_mode="HTML")
    except Exception as e:
        logger.exception("Failed to build full Martin report")
        await status_msg.edit_text(f"Something went wrong building the full report: {e}")'''

c2 = content.count(old2)
errors.append(("land use block", c2))
if c2 == 1:
    content = content.replace(old2, new2)

# --- 3. Handler registration ---
old3 = '''    app.add_handler(CommandHandler("fullreport", full_report))
    app.add_handler(CallbackQueryHandler(handle_land_use_callback, pattern=r"^lu:"))'''
new3 = '''    app.add_handler(CommandHandler("fullreport", full_report))
    app.add_handler(CommandHandler("martin", martin_report))
    app.add_handler(CommandHandler("martinstress", martin_stress_report))
    app.add_handler(CommandHandler("martintiershift", martin_tiershift_report))
    app.add_handler(CommandHandler("martinjurisdictions", martin_jurisdictions_report))
    app.add_handler(CommandHandler("martincra", martin_cra_report))
    app.add_handler(CommandHandler("martinvintage", martin_vintage_report))
    app.add_handler(CommandHandler("martinliquidity", martin_liquidity_report))
    app.add_handler(CommandHandler("martingrantors", martin_grantors_report))
    app.add_handler(CommandHandler("martinfullreport", martin_full_report))
    app.add_handler(CallbackQueryHandler(handle_land_use_callback, pattern=r"^lu:"))
    app.add_handler(CallbackQueryHandler(handle_martin_land_use_callback, pattern=r"^mlu:"))'''

c3 = content.count(old3)
errors.append(("handler registration", c3))
if c3 == 1:
    content = content.replace(old3, new3)

print("Match results:")
for label, count in errors:
    print(f"  [{label}] found {count} match(es)")

if all(count == 1 for _, count in errors):
    with open(path, "w") as f:
        f.write(content)
    print("\\nbot.py WRITTEN successfully with all Martin commands.")
else:
    print("\\nABORTED - not all blocks matched exactly once. No changes written.")
