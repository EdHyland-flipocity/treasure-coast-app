import os
from datetime import datetime, timedelta
from db import get_connection


def _admin_ids() -> set:
    raw = os.getenv("ADMIN_TELEGRAM_USER_IDS", "")
    return {int(x.strip()) for x in raw.split(",") if x.strip().isdigit()}


def is_admin(telegram_user_id: int) -> bool:
    return telegram_user_id in _admin_ids()


def upsert_subscriber(telegram_user_id: int, username: str, tier: str,
                       stars_paid: int, is_recurring: bool,
                       charge_id: str = None):
    """Insert or update a subscriber row after a successful payment."""
    expires_at = None
    if tier == "supporter":
        # Recurring subscription -- Telegram handles renewal, but we track
        # an expected expiry so we can flag anyone whose renewal silently
        # failed (e.g. insufficient Star balance) for follow-up.
        expires_at = datetime.now() + timedelta(days=31)

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO telegram_subscribers
                    (telegram_user_id, telegram_username, tier, tier_expires_at,
                     stars_paid, is_recurring, telegram_payment_charge_id, subscription_active)
                VALUES (%s, %s, %s, %s, %s, %s, %s, TRUE)
                ON DUPLICATE KEY UPDATE
                    telegram_username = VALUES(telegram_username),
                    tier = VALUES(tier),
                    tier_expires_at = VALUES(tier_expires_at),
                    stars_paid = stars_paid + VALUES(stars_paid),
                    is_recurring = VALUES(is_recurring),
                    telegram_payment_charge_id = VALUES(telegram_payment_charge_id),
                    subscription_active = TRUE
            """, (telegram_user_id, username, tier, expires_at, stars_paid, is_recurring, charge_id))
        conn.commit()
    finally:
        conn.close()


def get_subscriber(telegram_user_id: int):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM telegram_subscribers WHERE telegram_user_id = %s",
                (telegram_user_id,)
            )
            return cur.fetchone()
    finally:
        conn.close()


def get_tier(telegram_user_id: int) -> str:
    """Returns 'admin', 'founding', 'supporter', or 'free'."""
    if is_admin(telegram_user_id):
        return "admin"
    sub = get_subscriber(telegram_user_id)
    if not sub or not sub.get("subscription_active"):
        return "free"
    if sub["tier"] == "founding":
        return "founding"
    if sub["tier"] == "supporter":
        if sub["tier_expires_at"] and sub["tier_expires_at"] < datetime.now():
            return "free"
        return "supporter"
    return "free"
