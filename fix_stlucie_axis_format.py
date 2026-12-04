path = "www/stlucie_report/assets/js/app.js"

with open(path, "r") as f:
    content = f.read()

old = "yVol:{position:'right',grid:{display:false},ticks:{color:'#5C7088',callback:v=>(v/1000).toFixed(0)+'K'}},"
new = "yVol:{position:'right',grid:{display:false},ticks:{color:'#5C7088',callback:v=>v>=1000?(v/1000).toFixed(0)+'K':fmtNum(v)}},"

count = content.count(old)
if count == 0:
    print("No match found - checking for chart3's version specifically")
else:
    import shutil, datetime
    shutil.copy(path, f"{path}.bak-{datetime.date.today().isoformat()}-preaxisfix")
    content = content.replace(old, new)
    with open(path, "w") as f:
        f.write(content)
    print(f"Fixed {count} occurrence(s) - yVol axis now shows real numbers under 1000 instead of '0K'.")
