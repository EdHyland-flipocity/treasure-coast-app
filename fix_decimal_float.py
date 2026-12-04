path = "charts.py"
with open(path, "r") as f:
    content = f.read()

old = '        pct = [round((r[key] or 0) * 100.0 / (r["total"] or 1), 1) for r in data]'

new = '''        # MySQL SUM() returns Decimal via pymysql -- must cast to float
        # explicitly before mixing with a float literal, or Python raises
        # "unsupported operand type(s) for *: 'decimal.Decimal' and 'float'"
        pct = [round(float(r[key] or 0) * 100.0 / float(r["total"] or 1), 1) for r in data]'''

count = content.count(old)
if count != 1:
    print(f"ABORTED - expected 1 match, found {count}.")
else:
    import shutil, datetime
    shutil.copy(path, f"{path}.bak-{datetime.date.today().isoformat()}-predecimalfix")
    content = content.replace(old, new)
    with open(path, "w") as f:
        f.write(content)
    print("Fixed: line 220 now casts Decimal to float before multiplying.")
