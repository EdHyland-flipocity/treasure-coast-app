path = "bot.py"
with open(path, "r") as f:
    content = f.read()

old = '''async def _send_condo_detail(message, building: dict, is_edit: bool = False):
    detail = await asyncio.to_thread(
        condo_lookup.get_condo_building_detail, building["name"], building["county"], building["address"]
    )
    text = condo_lookup.format_building_message(detail)
    if is_edit:
        await message.edit_text(text, parse_mode="HTML")
    else:
        await message.reply_text(text, parse_mode="HTML")'''

new = '''async def _send_condo_detail(message, building: dict, is_edit: bool = False):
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
        await message.reply_photo(photo=chart_buf, caption=text, parse_mode="HTML")'''

count = content.count(old)
print(f"Match count: {count}")
if count == 1:
    content = content.replace(old, new)
    with open(path, "w") as f:
        f.write(content)
    print("bot.py WRITTEN successfully -- condo detail now sends chart + caption.")
else:
    print("ABORTED - no changes written.")
