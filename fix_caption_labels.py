path = "charts.py"
with open(path, "r") as f:
    content = f.read()

old = '''def get_summary_caption(land_use: str = "") -> str:
    data = get_price_cycle_data(land_use)
    if not data:
        return "No data available."
    latest = data[-1]
    total_txns = sum(int(r["transactions"]) for r in data)
    label = land_use if land_use else "All Property Types"
    # HTML parse mode -- far fewer characters need escaping than MarkdownV2
    return (
        f"<b>St. Lucie County \\u2014 {label}</b>\\n\\n"
        f"Latest avg price ({latest['yr']}): <b>${float(latest['avg_price'] or 0):,.0f}</b>\\n"
        f"Total transactions (2009-2025): <b>{total_txns:,}</b>\\n"
        f"Years covered: 2009-2025 (pre-2009 county data unreliable)"
    )'''

new = '''def get_summary_caption(land_use: str = "", display_label: str = "") -> str:
    data = get_price_cycle_data(land_use)
    if not data:
        return "No data available."
    latest = data[-1]
    total_txns = sum(int(r["transactions"]) for r in data)
    # display_label is the friendly button text (e.g. "Vacant Res."), passed
    # in by the caller -- falls back to the raw land_use value only if the
    # caller didn't supply one, so this stays usable from a plain script too.
    label = display_label or land_use or "All Property Types"
    return (
        f"<b>St. Lucie County \\u2014 {label}</b>\\n\\n"
        f"Latest avg price ({latest['yr']}): <b>${float(latest['avg_price'] or 0):,.0f}</b>\\n"
        f"Total transactions (2009-2025): <b>{total_txns:,}</b>\\n"
        f"Years covered: 2009-2025 (pre-2009 county data unreliable)"
    )'''

count = content.count(old)
if count != 1:
    print(f"ABORTED - expected 1 match, found {count}.")
else:
    content = content.replace(old, new)
    with open(path, "w") as f:
        f.write(content)
    print("charts.py updated: get_summary_caption now accepts display_label.")

# --- Now update bot.py to pass the friendly label through ---
path2 = "bot.py"
with open(path2, "r") as f:
    content2 = f.read()

old1 = '''    try:
        chart_buf = await asyncio.to_thread(generate_price_cycle_chart, "")
        caption = await asyncio.to_thread(get_summary_caption, "")
        await status_msg.delete()'''
new1 = '''    try:
        chart_buf = await asyncio.to_thread(generate_price_cycle_chart, "")
        caption = await asyncio.to_thread(get_summary_caption, "", "All Types")
        await status_msg.delete()'''

old2 = '''    code = query.data.split(":", 1)[1] if ":" in query.data else "all"
    land_use = CODE_TO_LANDUSE.get(code, "")

    # Dismiss Telegram's loading spinner immediately with a quick toast,
    # then do the slow DB+chart work, then edit the message in place.
    await query.answer(text="Updating chart...")

    try:
        chart_buf = await asyncio.to_thread(generate_price_cycle_chart, land_use)
        caption = await asyncio.to_thread(get_summary_caption, land_use)'''
new2 = '''    code = query.data.split(":", 1)[1] if ":" in query.data else "all"
    land_use = CODE_TO_LANDUSE.get(code, "")
    display_label = next((label for c, _, label in LAND_USE_OPTIONS if c == code), "All Types")

    # Dismiss Telegram's loading spinner immediately with a quick toast,
    # then do the slow DB+chart work, then edit the message in place.
    await query.answer(text="Updating chart...")

    try:
        chart_buf = await asyncio.to_thread(generate_price_cycle_chart, land_use)
        caption = await asyncio.to_thread(get_summary_caption, land_use, display_label)'''

errors = []
c1 = content2.count(old1)
c2 = content2.count(old2)
if c1 != 1: errors.append(f"block1 matched {c1}")
if c2 != 1: errors.append(f"block2 matched {c2}")

if errors:
    print("ABORTED on bot.py:", errors)
else:
    content2 = content2.replace(old1, new1).replace(old2, new2)
    with open(path2, "w") as f:
        f.write(content2)
    print("bot.py updated to pass friendly labels through.")
