path = "bot.py"
with open(path, "r") as f:
    content = f.read()

old = '''            [InlineKeyboardButton(f"{r[\\'name\\']} ({r[\\'county\\']}, {r[\\'unit_count\\']}u)", callback_data=f"condopick:{i}")]'''
new = '''            [InlineKeyboardButton(f"{r['name']} ({r['county']}, {r['unit_count']}u)", callback_data=f"condopick:{i}")]'''

count = content.count(old)
print(f"Match count: {count}")
if count == 1:
    content = content.replace(old, new)
    with open(path, "w") as f:
        f.write(content)
    print("Fixed the escaping bug.")
else:
    print("Pattern not found -- pasting the grep output back will let me target it precisely.")
