path = "condo_lookup.py"
with open(path, "r") as f:
    content = f.read()

errors = []

# 1. St. Lucie price trend: add sales count + preserve NAL-based stress convention
old1 = '''                cur.execute("""
                    SELECT YEAR(t.SaleDate) as yr,
                        ROUND(AVG(CASE WHEN t.NALCodeDescription LIKE 'Qual%%' THEN t.SalePrice END), 0) as avg_price
                    FROM stlucie_transfers t
                    JOIN stlucie_parcels p ON p.PropertyID = t.PropertyID
                    WHERE p.SubdivisionName = %s AND p.LandUse = '0400' AND p.SiteAddress = %s
                    AND t.SaleDate IS NOT NULL AND t.NALCodeDescription NOT LIKE '%%DO NOT USE%%'
                    AND YEAR(t.SaleDate) BETWEEN 2015 AND 2025
                    GROUP BY YEAR(t.SaleDate) ORDER BY yr
                """, (name, address))
                price_trend = cur.fetchall()'''
new1 = '''                cur.execute("""
                    SELECT YEAR(t.SaleDate) as yr,
                        COUNT(*) as sales,
                        ROUND(AVG(CASE WHEN t.NALCodeDescription LIKE 'Qual%%' THEN t.SalePrice END), 0) as avg_price,
                        SUM(CASE WHEN t.NALCodeDescription LIKE 'Dis%%' OR t.NALCodeDescription LIKE 'D2%%' THEN 1 ELSE 0 END) as nominal_transfers
                    FROM stlucie_transfers t
                    JOIN stlucie_parcels p ON p.PropertyID = t.PropertyID
                    WHERE p.SubdivisionName = %s AND p.LandUse = '0400' AND p.SiteAddress = %s
                    AND t.SaleDate IS NOT NULL AND t.NALCodeDescription NOT LIKE '%%DO NOT USE%%'
                    AND YEAR(t.SaleDate) BETWEEN 2015 AND 2025
                    GROUP BY YEAR(t.SaleDate) ORDER BY yr
                """, (name, address))
                price_trend = cur.fetchall()'''
c1 = content.count(old1)
errors.append(("St. Lucie price trend", c1))
if c1 == 1:
    content = content.replace(old1, new1)

# 2. Martin price trend: same addition, price-based stress convention preserved
old2 = '''                cur.execute("""
                    SELECT YEAR(t.SaleDate) as yr,
                        ROUND(AVG(CASE WHEN t.SalePrice > 100 THEN t.SalePrice END), 0) as avg_price
                    FROM martin_transfers t
                    JOIN martin_parcels p ON p.PropertyID = t.PropertyID
                    WHERE p.SubdivisionDescription = %s AND p.LandUseCode = '0400' AND p.SiteAddress = %s
                    AND t.SaleDate IS NOT NULL AND YEAR(t.SaleDate) BETWEEN 2015 AND 2025
                    GROUP BY YEAR(t.SaleDate) ORDER BY yr
                """, (name, address))
                price_trend = cur.fetchall()'''
new2 = '''                cur.execute("""
                    SELECT YEAR(t.SaleDate) as yr,
                        COUNT(*) as sales,
                        ROUND(AVG(CASE WHEN t.SalePrice > 100 THEN t.SalePrice END), 0) as avg_price,
                        SUM(CASE WHEN t.SalePrice <= 100 THEN 1 ELSE 0 END) as nominal_transfers
                    FROM martin_transfers t
                    JOIN martin_parcels p ON p.PropertyID = t.PropertyID
                    WHERE p.SubdivisionDescription = %s AND p.LandUseCode = '0400' AND p.SiteAddress = %s
                    AND t.SaleDate IS NOT NULL AND YEAR(t.SaleDate) BETWEEN 2015 AND 2025
                    GROUP BY YEAR(t.SaleDate) ORDER BY yr
                """, (name, address))
                price_trend = cur.fetchall()'''
c2 = content.count(old2)
errors.append(("Martin price trend", c2))
if c2 == 1:
    content = content.replace(old2, new2)

# 3. Add price_trend to the returned dict (anchor on the return statement's start)
old3 = '''            return {
                "name": name, "county": county, "address": address,
                "total_units": total_units,'''
new3 = '''            return {
                "name": name, "county": county, "address": address,
                "price_trend": price_trend,
                "total_units": total_units,'''
c3 = content.count(old3)
errors.append(("return dict", c3))
if c3 == 1:
    content = content.replace(old3, new3)

# 4. Add the chart generator + matplotlib imports at the top of the file
old4 = "from db import get_connection"
new4 = '''import io
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from db import get_connection

BG = "#060D1A"
TEAL = "#2ABFB0"
AMBER = "#D4A017"
TEXT = "#EDF2F7"
TEXT_DIM = "#5C7088"
GRID = "#1A2E4A"'''
c4 = content.count(old4)
errors.append(("imports", c4))
if c4 == 1:
    content = content.replace(old4, new4)

print("Match results:")
for label, count in errors:
    print(f"  [{label}] found {count} match(es)")

if all(count == 1 for _, count in errors):
    with open(path, "w") as f:
        f.write(content)
    print("\\ncondo_lookup.py WRITTEN successfully (part 1 of 2).")
else:
    print("\\nABORTED - no changes written.")
