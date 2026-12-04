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
    return (
        f"*St. Lucie County — {label}*\\n\\n"
        f"Latest avg price ({latest['yr']}): *${float(latest['avg_price'] or 0):,.0f}*\\n"
        f"Total transactions (2009–2025): *{total_txns:,}*\\n"
        f"Years covered: 2009–2025 \\\\(pre\\\\-2009 county data unreliable\\\\)"
    )'''

new = '''def get_summary_caption(land_use: str = "") -> str:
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

count = content.count(old)
if count != 1:
    print(f"ABORTED - expected 1 match, found {count}.")
else:
    content = content.replace(old, new)
    with open(path, "w") as f:
        f.write(content)
    print("Caption switched to HTML formatting.")
