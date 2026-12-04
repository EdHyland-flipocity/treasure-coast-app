path = "bot.py"
with open(path, "r") as f:
    content = f.read()

old = '''            [InlineKeyboardButton(f"{r['name']} ({r['county']}, {r['unit_count']}u)", callback_data=f"condopick:{i}")]'''
new = '''            [InlineKeyboardButton(f"{r['address']} ({r['unit_count']}u)", callback_data=f"condopick:{i}")]'''

count = content.count(old)
print(f"Match count: {count}")
if count == 1:
    content = content.replace(old, new)
    with open(path, "w") as f:
        f.write(content)
    print("Fixed -- buttons now show address instead of repeated building name.")
else:
    print("ABORTED - no changes written.")
