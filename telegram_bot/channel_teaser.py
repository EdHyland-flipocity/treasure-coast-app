"""
Posts a free-tier-style teaser to the public channel monthly.
Same restricted view as the bot's free /stlucie command -- last 3 years
only, no filter buttons here since it's a one-way channel post, not
interactive. Purpose is to drive DMs to the bot and paid signups.
"""
import os
import asyncio
import logging
from dotenv import load_dotenv
from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup

from charts import generate_price_cycle_chart, get_summary_caption

load_dotenv(override=True)
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHANNEL = os.getenv("CHANNEL_USERNAME")
BOT_USERNAME = os.getenv("BOT_USERNAME")

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
    filename=os.path.join(os.path.dirname(__file__), "channel_teaser.log"),
)
logger = logging.getLogger(__name__)

FREE_TIER_YEAR_MIN = 2023  # matches the bot's free-tier gate


async def main():
    if not TOKEN or not CHANNEL:
        raise RuntimeError("TELEGRAM_BOT_TOKEN or CHANNEL_USERNAME not found -- check .env")

    bot = Bot(token=TOKEN)

    chart_buf = await asyncio.to_thread(generate_price_cycle_chart, "", FREE_TIER_YEAR_MIN)
    caption = await asyncio.to_thread(get_summary_caption, "", "All Types", FREE_TIER_YEAR_MIN, is_free_tier=False)
    caption += (
        f"\n\n<b>Get the full picture \u2014 full 2009-2025 history, "
        f"stress index, tier shift, jurisdictions, vintage, liquidity, and grantor intelligence.</b>\n"
        f"Message @{BOT_USERNAME} or tap below to get started."
    )

    keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("Open Flipocity Analytics Bot", url=f"https://t.me/{BOT_USERNAME}")
    ]])

    try:
        await bot.send_photo(
            chat_id=CHANNEL,
            photo=chart_buf,
            caption=caption,
            parse_mode="HTML",
            reply_markup=keyboard,
        )
        logger.info("Teaser posted successfully to %s", CHANNEL)
    except Exception:
        logger.exception("Failed to post teaser to channel")
        raise


if __name__ == "__main__":
    asyncio.run(main())
