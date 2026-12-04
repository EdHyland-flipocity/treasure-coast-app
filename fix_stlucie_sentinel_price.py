path = "www/stlucie_report/api/data.php"

with open(path, "r") as f:
    content = f.read()

replacements = []

# 1. The shared $validNal variable (fixes sections 1-4 automatically)
replacements.append((
    '$validNal = "st.NALCodeDescription NOT LIKE \'%DO NOT USE%\'";',
    '$validNal = "st.NALCodeDescription NOT LIKE \'%DO NOT USE%\' AND NOT (st.SalePrice = 10990000 AND st.NALCodeDescription = \'D2-Administr\')";',
))

# 2. Jurisdictions (section 5) - uses 't' alias literally
replacements.append((
    """        WHERE t.SaleDate IS NOT NULL AND YEAR(t.SaleDate) BETWEEN 2009 AND 2025
        AND t.NALCodeDescription NOT LIKE '%DO NOT USE%'
        $landUse2Cond""",
    """        WHERE t.SaleDate IS NOT NULL AND YEAR(t.SaleDate) BETWEEN 2009 AND 2025
        AND t.NALCodeDescription NOT LIKE '%DO NOT USE%' AND NOT (t.SalePrice = 10990000 AND t.NALCodeDescription = 'D2-Administr')
        $landUse2Cond""",
))

# 3. Liquidity (section 8) - uses t1/t2/t3 aliases literally
replacements.append((
    """        FROM stlucie_transfers t1
        JOIN stlucie_transfers t2
            ON t1.PropertyID=t2.PropertyID AND t2.SaleDate>t1.SaleDate
            AND t2.SalePrice>10000 AND t2.DeedDescription='Warranty Deed'
            AND t2.NALCodeDescription NOT LIKE '%DO NOT USE%'
        WHERE t1.SalePrice>10000 AND t1.DeedDescription='Warranty Deed'
          AND t1.NALCodeDescription NOT LIKE '%DO NOT USE%'
          AND YEAR(t1.SaleDate) BETWEEN 2009 AND 2025
          AND NOT EXISTS(SELECT 1 FROM stlucie_transfers t3
              WHERE t3.PropertyID=t1.PropertyID
                AND t3.SaleDate>t1.SaleDate AND t3.SaleDate<t2.SaleDate
                AND t3.DeedDescription='Warranty Deed'
                AND t3.NALCodeDescription NOT LIKE '%DO NOT USE%')""",
    """        FROM stlucie_transfers t1
        JOIN stlucie_transfers t2
            ON t1.PropertyID=t2.PropertyID AND t2.SaleDate>t1.SaleDate
            AND t2.SalePrice>10000 AND t2.DeedDescription='Warranty Deed'
            AND t2.NALCodeDescription NOT LIKE '%DO NOT USE%'
            AND NOT (t2.SalePrice = 10990000 AND t2.NALCodeDescription = 'D2-Administr')
        WHERE t1.SalePrice>10000 AND t1.DeedDescription='Warranty Deed'
          AND t1.NALCodeDescription NOT LIKE '%DO NOT USE%'
          AND NOT (t1.SalePrice = 10990000 AND t1.NALCodeDescription = 'D2-Administr')
          AND YEAR(t1.SaleDate) BETWEEN 2009 AND 2025
          AND NOT EXISTS(SELECT 1 FROM stlucie_transfers t3
              WHERE t3.PropertyID=t1.PropertyID
                AND t3.SaleDate>t1.SaleDate AND t3.SaleDate<t2.SaleDate
                AND t3.DeedDescription='Warranty Deed'
                AND t3.NALCodeDescription NOT LIKE '%DO NOT USE%')""",
))

# 4. Top grantors (section 9) - uses 'st' alias literally (not the $validNal var)
replacements.append((
    """        WHERE st.DeedDescription='Warranty Deed' AND st.SalePrice BETWEEN 50000 AND 30000000
          AND st.Grantor IS NOT NULL AND st.Grantor!=''
          AND st.NALCodeDescription NOT LIKE '%DO NOT USE%'
          AND YEAR(st.SaleDate) BETWEEN 2009 AND 2025""",
    """        WHERE st.DeedDescription='Warranty Deed' AND st.SalePrice BETWEEN 50000 AND 30000000
          AND st.Grantor IS NOT NULL AND st.Grantor!=''
          AND st.NALCodeDescription NOT LIKE '%DO NOT USE%'
          AND NOT (st.SalePrice = 10990000 AND st.NALCodeDescription = 'D2-Administr')
          AND YEAR(st.SaleDate) BETWEEN 2009 AND 2025""",
))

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
    shutil.copy(path, f"{path}.bak-{datetime.date.today().isoformat()}-presentinelfix")
    for old, new in replacements:
        content = content.replace(old, new)
    with open(path, "w") as f:
        f.write(content)
    print("All 4 sentinel-price exclusions applied successfully.")
