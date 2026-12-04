path = "bot.py"
with open(path, "r") as f:
    content = f.read()

old = '    app.add_handler(CommandHandler("start", start))'
new = '    app.add_handler(CommandHandler("start", start))\n    app.add_handler(CommandHandler("help", start))'

count = content.count(old)
if count != 1:
    print(f"ABORTED - expected 1 match, found {count}.")
else:
    content = content.replace(old, new)
    with open("bot.py", "w") as f:
        f.write(content)
    print("Added /help as an alias for /start.")
