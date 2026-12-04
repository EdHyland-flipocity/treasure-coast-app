path = "www/stlucie_report/api/data.php"

with open(path, "r") as f:
    content = f.read()

replacements = [
    (
        "SUM(CASE WHEN st.NALCodeDescription LIKE 'Dis%' OR st.NALCodeDescription LIKE 'D2%' THEN 1 ELSE 0 END) AS nominal_transfers,\n            ROUND(SUM(CASE WHEN st.NALCodeDescription LIKE 'Dis%' OR st.NALCodeDescription LIKE 'D2%' THEN 1 ELSE 0 END)*100.0/COUNT(*),2) AS stress_index,",
        "SUM(CASE WHEN st.SalePrice <= 100 THEN 1 ELSE 0 END) AS nominal_transfers,\n            ROUND(SUM(CASE WHEN st.SalePrice <= 100 THEN 1 ELSE 0 END)*100.0/COUNT(*),2) AS stress_index,",
    ),
    (
        "ROUND(SUM(CASE WHEN st.NALCodeDescription LIKE 'Dis%' OR st.NALCodeDescription LIKE 'D2%' THEN 1 ELSE 0 END)*100.0/COUNT(*),2) AS stress_index\n        FROM stlucie_transfers st\n        $landUseJoin\n        WHERE st.SaleDate IS NOT NULL AND YEAR(st.SaleDate) BETWEEN 2000 AND 2025\n        AND $validNal\n        $landUseCond\n        GROUP BY YEAR(st.SaleDate),QUARTER(st.SaleDate) ORDER BY yr,qtr",
        "ROUND(SUM(CASE WHEN st.SalePrice <= 100 THEN 1 ELSE 0 END)*100.0/COUNT(*),2) AS stress_index\n        FROM stlucie_transfers st\n        $landUseJoin\n        WHERE st.SaleDate IS NOT NULL AND YEAR(st.SaleDate) BETWEEN 2000 AND 2025\n        AND $validNal\n        $landUseCond\n        GROUP BY YEAR(st.SaleDate),QUARTER(st.SaleDate) ORDER BY yr,qtr",
    ),
    (
        "// ── 3. Stress index (NAL-based — see note above on why this\n    //       differs from Martin's price<=100 method) ──────────\n    $stressData = $pdo->prepare(\"\n        SELECT YEAR(st.SaleDate) AS yr,\n            ROUND(SUM(CASE WHEN st.NALCodeDescription LIKE 'Dis%' OR st.NALCodeDescription LIKE 'D2%' THEN 1 ELSE 0 END)*100.0/COUNT(*),2) AS total_stress",
        "// ── 3. Stress index — price-based ($100 or less), matching\n    //       Martin's method and the UI's own documented definition\n    $stressData = $pdo->prepare(\"\n        SELECT YEAR(st.SaleDate) AS yr,\n            ROUND(SUM(CASE WHEN st.SalePrice <= 100 THEN 1 ELSE 0 END)*100.0/COUNT(*),2) AS total_stress",
    ),
]

errors = []
for i, (old, new) in enumerate(replacements):
    count = content.count(old)
    if count != 1:
        errors.append(f"  [replacement {i+1}] expected 1 match, found {count}")

if errors:
    print("ABORTED - no changes written. Problems found:")
    for e in errors:
        print(e)
else:
    import shutil, datetime
    shutil.copy(path, f"{path}.bak-{datetime.date.today().isoformat()}-prestressfix")
    for old, new in replacements:
        content = content.replace(old, new)
    with open(path, "w") as f:
        f.write(content)
    print("All 3 stress-index replacements applied successfully.")
