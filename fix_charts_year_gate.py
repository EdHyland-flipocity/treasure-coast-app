path = "charts.py"
with open(path, "r") as f:
    content = f.read()

old1 = '''def get_price_cycle_data(land_use: str = ""):
    """Mirrors the web dashboard's priceCycle query in data.php."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            if land_use:
                sql = """
                    SELECT YEAR(st.SaleDate) AS yr,
                        COUNT(*) AS transactions,
                        ROUND(AVG(CASE WHEN st.SalePrice>10000 AND st.SalePrice<30000000 THEN st.SalePrice END),0) AS avg_price
                    FROM stlucie_transfers_clean st
                    JOIN stlucie_parcels sp ON sp.PropertyID = st.PropertyID
                    WHERE st.SaleDate IS NOT NULL AND YEAR(st.SaleDate) BETWEEN 2009 AND 2025
                    AND sp.LandUseDescription = %s
                    GROUP BY YEAR(st.SaleDate) ORDER BY yr
                """
                cur.execute(sql, (land_use,))
            else:
                sql = """
                    SELECT YEAR(SaleDate) AS yr,
                        COUNT(*) AS transactions,
                        ROUND(AVG(CASE WHEN SalePrice>10000 AND SalePrice<30000000 THEN SalePrice END),0) AS avg_price
                    FROM stlucie_transfers_clean
                    WHERE SaleDate IS NOT NULL AND YEAR(SaleDate) BETWEEN 2009 AND 2025
                    GROUP BY YEAR(SaleDate) ORDER BY yr
                """
                cur.execute(sql)
            return cur.fetchall()
    finally:
        conn.close()'''

new1 = '''def get_price_cycle_data(land_use: str = "", year_min: int = 2009):
    """Mirrors the web dashboard's priceCycle query in data.php.
    year_min lets the free tier be gated to a recent-years-only view."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            if land_use:
                sql = """
                    SELECT YEAR(st.SaleDate) AS yr,
                        COUNT(*) AS transactions,
                        ROUND(AVG(CASE WHEN st.SalePrice>10000 AND st.SalePrice<30000000 THEN st.SalePrice END),0) AS avg_price
                    FROM stlucie_transfers_clean st
                    JOIN stlucie_parcels sp ON sp.PropertyID = st.PropertyID
                    WHERE st.SaleDate IS NOT NULL AND YEAR(st.SaleDate) BETWEEN %s AND 2025
                    AND sp.LandUseDescription = %s
                    GROUP BY YEAR(st.SaleDate) ORDER BY yr
                """
                cur.execute(sql, (year_min, land_use))
            else:
                sql = """
                    SELECT YEAR(SaleDate) AS yr,
                        COUNT(*) AS transactions,
                        ROUND(AVG(CASE WHEN SalePrice>10000 AND SalePrice<30000000 THEN SalePrice END),0) AS avg_price
                    FROM stlucie_transfers_clean
                    WHERE SaleDate IS NOT NULL AND YEAR(SaleDate) BETWEEN %s AND 2025
                    GROUP BY YEAR(SaleDate) ORDER BY yr
                """
                cur.execute(sql, (year_min,))
            return cur.fetchall()
    finally:
        conn.close()'''

old2 = '''def generate_price_cycle_chart(land_use: str = "") -> io.BytesIO:
    """Returns a PNG image (as BytesIO) of the St. Lucie price cycle chart."""
    data = get_price_cycle_data(land_use)'''

new2 = '''def generate_price_cycle_chart(land_use: str = "", year_min: int = 2009) -> io.BytesIO:
    """Returns a PNG image (as BytesIO) of the St. Lucie price cycle chart."""
    data = get_price_cycle_data(land_use, year_min)'''

old3 = '''    title = "St. Lucie County — Market Cycle (2009–2025)"
    if land_use:
        title += f"\\n{land_use}"'''

new3 = '''    title = f"St. Lucie County \\u2014 Market Cycle ({year_min}\\u20132025)"
    if land_use:
        title += f"\\n{land_use}"'''

old4 = '''def get_summary_caption(land_use: str = "", display_label: str = "") -> str:
    data = get_price_cycle_data(land_use)
    if not data:
        return "No data available."
    latest = data[-1]
    total_txns = sum(int(r["transactions"]) for r in data)
    # display_label is the friendly button text (e.g. "Vacant Res."), passed
    # in by the caller -- falls back to the raw land_use value only if the
    # caller didn't supply one, so this stays usable from a plain script too.
    label = display_label or land_use or "All Property Types"
    return (
        f"<b>St. Lucie County \\u2014 {label}</b>\\n\\n"
        f"Latest avg price ({latest['yr']}): <b>${float(latest['avg_price'] or 0):,.0f}</b>\\n"
        f"Total transactions (2009-2025): <b>{total_txns:,}</b>\\n"
        f"Years covered: 2009-2025 (pre-2009 county data unreliable)"
    )'''

new4 = '''def get_summary_caption(land_use: str = "", display_label: str = "", year_min: int = 2009, is_free_tier: bool = False) -> str:
    data = get_price_cycle_data(land_use, year_min)
    if not data:
        return "No data available."
    latest = data[-1]
    total_txns = sum(int(r["transactions"]) for r in data)
    label = display_label or land_use or "All Property Types"
    caption = (
        f"<b>St. Lucie County \\u2014 {label}</b>\\n\\n"
        f"Latest avg price ({latest['yr']}): <b>${float(latest['avg_price'] or 0):,.0f}</b>\\n"
        f"Total transactions ({year_min}-2025): <b>{total_txns:,}</b>\\n"
        f"Years covered: {year_min}-2025"
    )
    if is_free_tier:
        caption += "\\n\\n<i>Free tier: last 3 years, limited filters. /supporter or /founding unlocks full 2009-2025 history + all filters.</i>"
    elif year_min == 2009:
        caption += " (pre-2009 county data unreliable)"
    return caption'''

replacements = [(old1,new1),(old2,new2),(old3,new3),(old4,new4)]
errors = []
for i,(old,new) in enumerate(replacements):
    c = content.count(old)
    if c != 1:
        errors.append(f"block {i+1} matched {c}")

if errors:
    print("ABORTED:", errors)
else:
    for old,new in replacements:
        content = content.replace(old,new)
    with open(path,"w") as f:
        f.write(content)
    print("charts.py updated with year_min gating.")
