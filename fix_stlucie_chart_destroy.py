path = "www/stlucie_report/assets/js/app.js"

with open(path, "r") as f:
    content = f.read()

# Each chart function starts with the same two-line pattern:
#   const ctx = document.getElementById('chartN');
#   if (!ctx||!data) return;
# Insert a destroy-existing-instance check right after that guard, before
# each function's own logic begins.
targets = [
    ("const ctx = document.getElementById('chart1');\n    if (!ctx||!data) return;", "chart1"),
    ("const ctx=document.getElementById('chart2');\n    if(!ctx||!data) return;", "chart2"),
    ("const ctx=document.getElementById('chart3');\n    if(!ctx||!data) return;", "chart3"),
    ("const ctx=document.getElementById('chart4');\n    if(!ctx||!data) return;", "chart4"),
    ("const ctx=document.getElementById('chart5');\n    if(!ctx||!data) return;", "chart5"),
    ("const ctx=document.getElementById('chart7');\n    if(!ctx||!data) return;", "chart7"),
    ("const ctx=document.getElementById('chartLiq');\n    if(!ctx||!data) return;", "chartLiq"),
]

errors = []
for old, label in targets:
    count = content.count(old)
    if count != 1:
        errors.append(f"  [{label}] expected 1 match, found {count}")

if errors:
    print("ABORTED - no changes written. Problems found:")
    for e in errors:
        print(e)
else:
    import shutil, datetime
    shutil.copy(path, f"{path}.bak-{datetime.date.today().isoformat()}-prechartdestroy")
    for old, label in targets:
        new = old + "\n    const existingChart = Chart.getChart(ctx);\n    if (existingChart) existingChart.destroy();"
        content = content.replace(old, new)
    with open(path, "w") as f:
        f.write(content)
    print(f"Added destroy-before-recreate to all {len(targets)} chart functions.")
