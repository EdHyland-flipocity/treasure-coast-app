path = "bot.py"
with open(path, "r") as f:
    content = f.read()

errors = []

# 1. Add the missing import
old1 = "import flip_charts"
new1 = "import flip_charts\nimport condo_lookup"
c1 = content.count(old1)
errors.append(("import condo_lookup", c1))
if c1 == 1:
    content = content.replace(old1, new1)

# 2. Register the three condo commands + the callback handler
old2 = '    app.add_handler(CommandHandler("flipbuyer", flip_buyer_lookup))\n    app.add_handler(CallbackQueryHandler(handle_land_use_callback, pattern=r"^lu:"))'
new2 = '''    app.add_handler(CommandHandler("flipbuyer", flip_buyer_lookup))
    app.add_handler(CommandHandler("condo", condo_search_all))
    app.add_handler(CommandHandler("condomartin", condo_search_martin))
    app.add_handler(CommandHandler("condostlucie", condo_search_stlucie))
    app.add_handler(CallbackQueryHandler(handle_condo_pick_callback, pattern=r"^condopick:"))
    app.add_handler(CallbackQueryHandler(handle_land_use_callback, pattern=r"^lu:"))'''
c2 = content.count(old2)
errors.append(("handler registration", c2))
if c2 == 1:
    content = content.replace(old2, new2)

# 3. Add the three async wrapper functions (lambdas would silently fail --
#    python-telegram-bot needs a real async def, not lambda-wrapping-a-coroutine)
anchor = "async def condo_search(update: Update, context: ContextTypes.DEFAULT_TYPE, county_filter):"
c3 = content.count(anchor)
errors.append(("condo_search anchor", c3))
if c3 == 1:
    wrappers = '''async def condo_search_all(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await condo_search(update, context, None)


async def condo_search_martin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await condo_search(update, context, "Martin")


async def condo_search_stlucie(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await condo_search(update, context, "St. Lucie")


''' + anchor
    content = content.replace(anchor, wrappers, 1)

print("Match results:")
for label, count in errors:
    print(f"  [{label}] found {count} match(es)")

if all(count == 1 for _, count in errors):
    with open(path, "w") as f:
        f.write(content)
    print("\nbot.py WRITTEN successfully -- condo commands fully wired.")
else:
    print("\nABORTED - no changes written.")
