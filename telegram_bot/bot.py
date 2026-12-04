import os
import asyncio
import logging
from dotenv import load_dotenv
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup, InputMediaPhoto,
    LabeledPrice,
)
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, ContextTypes,
    PreCheckoutQueryHandler, MessageHandler, filters,
)

from charts import (
    generate_price_cycle_chart, get_summary_caption,
    generate_stress_chart, generate_tier_shift_chart, generate_jurisdiction_chart,
    generate_vintage_chart, generate_liquidity_chart, get_grantors_message,
)
import martin_charts
import flip_charts
import condo_lookup
from subscribers import upsert_subscriber, get_tier

load_dotenv(override=True)
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Pricing in Telegram Stars. Anchored to Telegram's ~$0.013/Star creator
# payout rate as of mid-2026 -- re-check this rate periodically, it can
# drift. See DATA_QUALITY_LESSONS.md-style note: real net revenue after
# Fragment (~5%) + exchange fees runs closer to $8.50/$21 than $10/$25.
STARS_SUPPORTER_MONTHLY = 750   # ~$10/mo nominal
STARS_FOUNDING_ONETIME = 1900   # ~$25 one-time, lifetime

LAND_USE_OPTIONS = [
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
        text = f"\u2713 {label}" if code == selected_code else label
        row.append(InlineKeyboardButton(text, callback_data=f"mlu:{code}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    if tier == "free":
        buttons.append([InlineKeyboardButton("\ud83d\udd13 Unlock full history & filters", callback_data="mlu:upsell")])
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
        await status_msg.edit_text(f"Something went wrong building the full report: {e}")


def build_keyboard(selected_code: str = "all", tier: str = "free") -> InlineKeyboardMarkup:
    options = LAND_USE_OPTIONS if tier != "free" else [
        opt for opt in LAND_USE_OPTIONS if opt[0] in FREE_TIER_ALLOWED_CODES
    ]
    buttons = []
    row = []
    for code, _, label in options:
        text = f"\u2713 {label}" if code == selected_code else label
        row.append(InlineKeyboardButton(text, callback_data=f"lu:{code}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    if tier == "free":
        buttons.append([InlineKeyboardButton("\ud83d\udd13 Unlock full history & filters", callback_data="lu:upsell")])
    return InlineKeyboardMarkup(buttons)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Flipocity Analytics bot is alive.\n\n"
        "<b>Free</b>\n"
        "/stlucie - market cycle (last 3 years, limited filters)\n\n"
        "<b>Supporter / Founding</b>\n"
        "/martin market cycle \n"
        "/stlucie - full 2009-2025 history, all filters\n"
        "/stress - market stress index\n"
        "/tiershift - price tier distribution\n"
        "/jurisdictions - sub-market by city\n"
        "/vintage - housing stock age profile\n"
        "/liquidity - resale hold-time trends\n"
        "/grantors - top sellers/developers\n"
        "/fullreport - everything in one go\n\n"
        "<b>Condo Dashboard</b>\n"
        "/condo &lt;building&gt; - building lookup + chart\n"
        "/sellerradar &lt;building&gt; - motivated seller radar\n"
        "/matchmaker &lt;building&gt; - seller-buyer matches\n"
        "/portfolio &lt;building&gt; - owner concentration report\n"
        "/newowners &lt;building&gt; - new owners, last 90 days\n\n"
        "<b>Get access</b>\n"
        "/supporter - $10/mo, renews automatically\n"
        "/founding - $25 one-time, lifetime\n"
        "/status - check your current tier",
        parse_mode="HTML",
    )


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tier = get_tier(update.effective_user.id)
    labels = {
        "free": "Free", "supporter": "Supporter ($10/mo)",
        "founding": "Founding Supporter (lifetime)", "admin": "Admin (full access)",
    }
    await update.message.reply_text(f"Your current tier: {labels.get(tier, 'Free')}")


async def whoami(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    await update.message.reply_text(
        f"Your Telegram numeric user ID is: {user.id}\n\n"
        f"Add this to ADMIN_TELEGRAM_USER_IDS in .env to grant admin access."
    )


async def stlucie_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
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
        await status_msg.edit_text(f"Something went wrong generating that report: {e}")


async def handle_land_use_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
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
        await query.answer(text="Something went wrong updating that filter.", show_alert=True)


# ── Payments ──────────────────────────────────────────────────

async def supporter_invoice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Recurring Stars subscriptions are only supported via createInvoiceLink,
    # not sendInvoice (confirmed via a real TypeError -- sendInvoice's Bot API
    # method doesn't accept subscription_period at all). So we build a link
    # and hand it to the user as a button instead of an inline invoice card.
    link = await context.bot.create_invoice_link(
        title="Flipocity Supporter",
        description="Monthly access to full market reports across all counties, "
                     "stress index, tier shift, liquidity, and grantor intelligence.",
        payload="supporter_monthly",
        provider_token="",
        currency="XTR",
        prices=[LabeledPrice("Supporter (1 month)", STARS_SUPPORTER_MONTHLY)],
        subscription_period=2592000,  # 30 days -- the only value Telegram currently allows
    )
    keyboard = InlineKeyboardMarkup([[InlineKeyboardButton(f"Subscribe \u2b50 {STARS_SUPPORTER_MONTHLY}/mo", url=link)]])
    await update.message.reply_text(
        "Flipocity Supporter — $10/month equivalent, renews automatically via your Telegram Stars balance.",
        reply_markup=keyboard,
    )


async def founding_invoice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await context.bot.send_invoice(
        chat_id=update.effective_chat.id,
        title="Flipocity Founding Supporter",
        description="One-time payment. Lifetime full-report access, no recurring charge.",
        payload="founding_lifetime",
        provider_token="",
        currency="XTR",
        prices=[LabeledPrice("Founding Supporter (lifetime)", STARS_FOUNDING_ONETIME)],
    )


async def pre_checkout(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.pre_checkout_query
    # Telegram requires an answer within 10 seconds or the payment is
    # automatically cancelled on the user's end. No extra validation
    # needed here since payload values are fixed/known.
    if query.invoice_payload in ("supporter_monthly", "founding_lifetime"):
        await query.answer(ok=True)
    else:
        await query.answer(ok=False, error_message="Unknown product.")


async def successful_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    payment = update.message.successful_payment
    user = update.effective_user

    if payment.invoice_payload == "supporter_monthly":
        tier = "supporter"
        is_recurring = True
    elif payment.invoice_payload == "founding_lifetime":
        tier = "founding"
        is_recurring = False
    else:
        logger.warning("Unknown payload in successful_payment: %s", payment.invoice_payload)
        return

    upsert_subscriber(
        telegram_user_id=user.id,
        username=user.username or user.first_name,
        tier=tier,
        stars_paid=payment.total_amount,
        is_recurring=is_recurring,
        charge_id=payment.telegram_payment_charge_id,
    )

    if tier == "founding":
        msg = "Thank you for becoming a Founding Supporter! Lifetime access is active."
    else:
        msg = "Thank you for subscribing! Your Supporter access is active and will renew monthly."
    await update.message.reply_text(msg)


PREMIUM_PAYWALL_MSG = (
    "This report is available to Supporters and Founding Supporters.\n\n"
    "/supporter \u2014 $10/mo, renews automatically\n"
    "/founding \u2014 $25 one-time, lifetime access"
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


async def flip_velocity_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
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
            "Usage: /flipbuyer <name>\nExample: /flipbuyer SMITH"
        )
        return
    query = " ".join(context.args)
    try:
        status, data = await asyncio.to_thread(flip_charts.search_flip_buyer, query)
        if status == "none":
            await update.message.reply_text(f"No flip buyers found matching \"{query}\".")
        elif status == "ambiguous":
            names = "\n".join(f"\u2022 {n}" for n in data)
            await update.message.reply_text(
                f"Multiple buyers match \"{query}\" \u2014 try a more specific name:\n\n{names}"
            )
        else:
            msg = flip_charts.format_buyer_lookup_message(data["buyer"], data["summary"], data["flips"])
            await update.message.reply_text(msg, parse_mode="HTML")
    except Exception as e:
        logger.exception("Failed to look up flip buyer %s", query)
        await update.message.reply_text(f"Something went wrong: {e}")


async def condo_search_all(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await condo_search(update, context, None)


async def condo_search_martin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await condo_search(update, context, "Martin")


async def condo_search_stlucie(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await condo_search(update, context, "St. Lucie")


async def condo_search(update: Update, context: ContextTypes.DEFAULT_TYPE, county_filter):
    tier = get_tier(update.effective_user.id)
    if tier == "free":
        await update.message.reply_text(PREMIUM_PAYWALL_MSG)
        return
    if not context.args:
        scope = county_filter or "Martin + St. Lucie"
        await update.message.reply_text(f"Usage: /condo <building name>\nSearching: {scope}")
        return
    query = " ".join(context.args)
    try:
        results = await asyncio.to_thread(condo_lookup.search_condo_buildings, query, county_filter)
        if not results:
            await update.message.reply_text(f"No condo buildings found matching \"{query}\".")
            return
        if len(results) == 1:
            await _send_condo_detail(update.message, results[0])
            return
        context.user_data["condo_search_results"] = results
        buttons = [
            [InlineKeyboardButton(f"{r['address']} ({r['unit_count']}u)", callback_data=f"condopick:{i}")]
            for i, r in enumerate(results)
        ]
        await update.message.reply_text(
            f"Found {len(results)} matches for \"{query}\" \u2014 pick one:",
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
    chart_buf = await asyncio.to_thread(condo_lookup.generate_condo_chart, detail)
    if is_edit:
        # Telegram can't edit a text message into a photo message -- delete
        # the "pick one" list and send a fresh photo message instead.
        await message.delete()
        await message.chat.send_photo(photo=chart_buf, caption=text, parse_mode="HTML")
    else:
        await message.reply_photo(photo=chart_buf, caption=text, parse_mode="HTML")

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

def main():
    if not TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN not found -- check telegram_bot/.env")
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", start))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("whoami", whoami))
    app.add_handler(CommandHandler("stlucie", stlucie_report))
    app.add_handler(CommandHandler("supporter", supporter_invoice))
    app.add_handler(CommandHandler("founding", founding_invoice))
    app.add_handler(CommandHandler("stress", stress_report))
    app.add_handler(CommandHandler("tiershift", tiershift_report))
    app.add_handler(CommandHandler("jurisdictions", jurisdictions_report))
    app.add_handler(CommandHandler("vintage", vintage_report))
    app.add_handler(CommandHandler("liquidity", liquidity_report))
    app.add_handler(CommandHandler("grantors", grantors_report))
    app.add_handler(CommandHandler("fullreport", full_report))
    app.add_handler(CommandHandler("martin", martin_report))
    app.add_handler(CommandHandler("martinstress", martin_stress_report))
    app.add_handler(CommandHandler("martintiershift", martin_tiershift_report))
    app.add_handler(CommandHandler("martinjurisdictions", martin_jurisdictions_report))
    app.add_handler(CommandHandler("martincra", martin_cra_report))
    app.add_handler(CommandHandler("martinvintage", martin_vintage_report))
    app.add_handler(CommandHandler("martinliquidity", martin_liquidity_report))
    app.add_handler(CommandHandler("martingrantors", martin_grantors_report))
    app.add_handler(CommandHandler("martinfullreport", martin_full_report))
    app.add_handler(CommandHandler("flipvelocity", flip_velocity_report))
    app.add_handler(CommandHandler("topflippers", top_flippers_report))
    app.add_handler(CommandHandler("flipbuyer", flip_buyer_lookup))
    app.add_handler(CommandHandler("condo", condo_search_all))
    app.add_handler(CommandHandler("condomartin", condo_search_martin))
    app.add_handler(CommandHandler("condostlucie", condo_search_stlucie))
    app.add_handler(CallbackQueryHandler(handle_condo_pick_callback, pattern=r"^condopick:"))
    app.add_handler(CallbackQueryHandler(handle_land_use_callback, pattern=r"^lu:"))
    app.add_handler(CallbackQueryHandler(handle_martin_land_use_callback, pattern=r"^mlu:"))
    app.add_handler(CommandHandler("sellerradar", sellerradar_all))
    app.add_handler(CommandHandler("sellerradarmartin", sellerradar_martin))
    app.add_handler(CommandHandler("sellerradarstlucie", sellerradar_stlucie))
    app.add_handler(CallbackQueryHandler(handle_radar_pick_callback, pattern=r"^radarpick:"))
    app.add_handler(CommandHandler("matchmaker", matchmaker_all))
    app.add_handler(CommandHandler("matchmakermartin", matchmaker_martin))
    app.add_handler(CommandHandler("matchmakerstlucie", matchmaker_stlucie))
    app.add_handler(CallbackQueryHandler(handle_matchmaker_pick_callback, pattern=r"^matchmakerpick:"))
    app.add_handler(CommandHandler("portfolio", portfolio_all))
    app.add_handler(CommandHandler("portfoliomartin", portfolio_martin))
    app.add_handler(CommandHandler("portfoliostlucie", portfolio_stlucie))
    app.add_handler(CallbackQueryHandler(handle_portfolio_pick_callback, pattern=r"^portfoliopick:"))
    app.add_handler(CommandHandler("newowners", newowners_all))
    app.add_handler(CommandHandler("newownersmartin", newowners_martin))
    app.add_handler(CommandHandler("newownersstlucie", newowners_stlucie))
    app.add_handler(CallbackQueryHandler(handle_newowners_pick_callback, pattern=r"^newownerspick:"))
    app.add_handler(PreCheckoutQueryHandler(pre_checkout))
    app.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment))
    logger.info("Bot starting (polling mode)...")
    app.run_polling()


if __name__ == "__main__":
    main()
