path = "bot.py"
with open(path, "r") as f:
    content = f.read()

old = '''async def supporter_invoice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await context.bot.send_invoice(
        chat_id=update.effective_chat.id,
        title="Flipocity Supporter",
        description="Monthly access to full market reports across all counties, "
                     "stress index, tier shift, liquidity, and grantor intelligence.",
        payload="supporter_monthly",
        provider_token="",  # empty string required for Stars payments
        currency="XTR",
        prices=[LabeledPrice("Supporter (1 month)", STARS_SUPPORTER_MONTHLY)],
        subscription_period=2592000,  # 30 days -- the only value Telegram currently allows
    )'''

new = '''async def supporter_invoice(update: Update, context: ContextTypes.DEFAULT_TYPE):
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
    keyboard = InlineKeyboardMarkup([[InlineKeyboardButton(f"Subscribe \\u2b50 {STARS_SUPPORTER_MONTHLY}/mo", url=link)]])
    await update.message.reply_text(
        "Flipocity Supporter — $10/month equivalent, renews automatically via your Telegram Stars balance.",
        reply_markup=keyboard,
    )'''

count = content.count(old)
if count != 1:
    print(f"ABORTED - expected 1 match, found {count}.")
else:
    content = content.replace(old, new)
    with open(path, "w") as f:
        f.write(content)
    print("supporter_invoice fixed to use create_invoice_link + button.")
