"""
Run monthly (via systemd timer) to push the full St. Lucie report to every
active paid subscriber. Uses a plain telegram.Bot instance rather than the
polling Application, since this runs as a one-shot job, not a long-lived
listener.
"""
import os
import asyncio
import logging
from datetime import datetime
from dotenv import load_dotenv
from telegram import Bot, InputMediaPhoto
from telegram.error import Forbidden, BadRequest

from db import get_connection
from charts import (
    generate_price_cycle_chart, generate_stress_chart, generate_tier_shift_chart,
    generate_jurisdiction_chart, generate_vintage_chart, generate_liquidity_chart,
    get_grantors_message,
)

load_dotenv(override=True)
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
    filename=os.path.join(os.path.dirname(__file__), "monthly_report.log"),
)
logger = logging.getLogger(__name__)


def get_active_paid_subscribers():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT telegram_user_id, telegram_username, tier, tier_expires_at
                FROM telegram_subscribers
                WHERE subscription_active = TRUE
                  AND tier IN ('supporter', 'founding')
                  AND (tier != 'supporter' OR tier_expires_at IS NULL OR tier_expires_at > NOW())
            """)
            return cur.fetchall()
    finally:
        conn.close()


async def send_report_to_subscriber(bot: Bot, telegram_user_id: int):
    price_chart = await asyncio.to_thread(generate_price_cycle_chart, "", 2009)
    stress_chart = await asyncio.to_thread(generate_stress_chart)
    tier_chart = await asyncio.to_thread(generate_tier_shift_chart)
    juris_chart = await asyncio.to_thread(generate_jurisdiction_chart)
    vintage_chart = await asyncio.to_thread(generate_vintage_chart)
    liq_chart = await asyncio.to_thread(generate_liquidity_chart)

    month_label = datetime.now().strftime("%B %Y")
    media = [
        InputMediaPhoto(price_chart, caption=f"Flipocity Monthly Report \u2014 {month_label}\n\nMarket Cycle (2009-2025)"),
        InputMediaPhoto(stress_chart, caption="Market Stress Index"),
        InputMediaPhoto(tier_chart, caption="Price Tier Shift"),
        InputMediaPhoto(juris_chart, caption="Sub-Market by Jurisdiction"),
        InputMediaPhoto(vintage_chart, caption="Housing Stock Vintage"),
        InputMediaPhoto(liq_chart, caption="The Liquidity Clock"),
    ]
    await bot.send_media_group(chat_id=telegram_user_id, media=media)
    grantors_msg = await asyncio.to_thread(get_grantors_message)
    await bot.send_message(chat_id=telegram_user_id, text=grantors_msg, parse_mode="HTML")


async def main():
    if not TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN not found -- check .env")
    bot = Bot(token=TOKEN)
    subscribers = get_active_paid_subscribers()
    logger.info("Monthly report run starting. %d active paid subscriber(s).", len(subscribers))

    sent, failed = 0, 0
    for sub in subscribers:
        uid = sub["telegram_user_id"]
        try:
            await send_report_to_subscriber(bot, uid)
            sent += 1
            logger.info("Sent monthly report to user_id=%s (%s)", uid, sub.get("telegram_username"))
        except Forbidden:
            # User blocked the bot -- log and move on, don't crash the whole run
            logger.warning("User %s has blocked the bot, skipping.", uid)
            failed += 1
        except BadRequest as e:
            logger.error("BadRequest sending to %s: %s", uid, e)
            failed += 1
        except Exception:
            logger.exception("Unexpected error sending to %s", uid)
            failed += 1
        # Small delay between sends to stay well under Telegram's rate limits
        await asyncio.sleep(1.5)

    logger.info("Monthly report run complete. Sent: %d, Failed: %d", sent, failed)


if __name__ == "__main__":
    asyncio.run(main())
