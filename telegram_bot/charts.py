import io
import matplotlib
matplotlib.use("Agg")  # no display needed, just render to file/bytes
import matplotlib.pyplot as plt
from db import get_connection

# Colors matching the web dashboard's dark theme
BG = "#060D1A"
PANEL = "#0B1525"
TEAL = "#2ABFB0"
AMBER = "#D4A017"
TEXT = "#EDF2F7"
TEXT_DIM = "#5C7088"
GRID = "#1A2E4A"


def get_price_cycle_data(land_use: str = "", year_min: int = 2009):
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
        conn.close()


def generate_price_cycle_chart(land_use: str = "", year_min: int = 2009) -> io.BytesIO:
    """Returns a PNG image (as BytesIO) of the St. Lucie price cycle chart."""
    data = get_price_cycle_data(land_use, year_min)

    years = [str(row["yr"]) for row in data]
    prices = [float(row["avg_price"]) if row["avg_price"] else 0 for row in data]
    volumes = [int(row["transactions"]) for row in data]

    fig, ax1 = plt.subplots(figsize=(10, 6), facecolor=BG)
    ax1.set_facecolor(BG)

    ax2 = ax1.twinx()
    ax2.bar(years, volumes, color=TEAL, alpha=0.18, width=0.6, label="Transactions")
    ax2.set_ylabel("Transactions", color=TEXT_DIM, fontsize=10)
    ax2.tick_params(axis="y", colors=TEXT_DIM)
    ax2.spines["top"].set_visible(False)

    ax1.plot(years, prices, color=TEAL, linewidth=2.5, marker="o", markersize=5,
              markerfacecolor=TEAL, zorder=10, label="Avg Sale Price")
    ax1.set_ylabel("Avg Sale Price ($)", color=TEXT, fontsize=10)
    ax1.tick_params(axis="x", colors=TEXT_DIM, rotation=45)
    ax1.tick_params(axis="y", colors=TEXT_DIM)
    ax1.yaxis.set_major_formatter(lambda v, pos: f"${v/1000:.0f}K" if v < 1e6 else f"${v/1e6:.1f}M")
    ax1.grid(color=GRID, linewidth=0.5, alpha=0.6)
    ax1.set_axisbelow(True)

    for spine in ax1.spines.values():
        spine.set_color(GRID)

    title = f"St. Lucie County \u2014 Market Cycle ({year_min}\u20132025)"
    if land_use:
        title += f"\n{land_use}"
    ax1.set_title(title, color=TEXT, fontsize=13, fontweight="bold", pad=16)

    fig.legend(loc="upper left", bbox_to_anchor=(0.08, 0.88), facecolor=PANEL,
               edgecolor=GRID, labelcolor=TEXT, fontsize=9)

    plt.tight_layout()

    buf = io.BytesIO()
    plt.savefig(buf, format="png", facecolor=BG, dpi=150)
    plt.close(fig)
    buf.seek(0)
    return buf


def get_summary_caption(land_use: str = "", display_label: str = "", year_min: int = 2009, is_free_tier: bool = False) -> str:
    data = get_price_cycle_data(land_use, year_min)
    if not data:
        return "No data available."
    latest = data[-1]
    total_txns = sum(int(r["transactions"]) for r in data)
    label = display_label or land_use or "All Property Types"
    caption = (
        f"<b>St. Lucie County \u2014 {label}</b>\n\n"
        f"Latest avg price ({latest['yr']}): <b>${float(latest['avg_price'] or 0):,.0f}</b>\n"
        f"Total transactions ({year_min}-2025): <b>{total_txns:,}</b>\n"
        f"Years covered: {year_min}-2025"
    )
    if is_free_tier:
        caption += "\n\n<i>Free tier: last 3 years, limited filters. /supporter or /founding unlocks full 2009-2025 history + all filters.</i>"
    elif year_min == 2009:
        caption += " (pre-2009 county data unreliable)"
    return caption


# ── Premium sections (Supporter/Founding only) ──────────────
# Each mirrors the corresponding section in www/stlucie_report/api/data.php

def _style_axes(ax, ax2=None):
    ax.set_facecolor(BG)
    ax.tick_params(axis="x", colors=TEXT_DIM, rotation=45)
    ax.tick_params(axis="y", colors=TEXT_DIM)
    ax.grid(color=GRID, linewidth=0.5, alpha=0.6)
    ax.set_axisbelow(True)
    for spine in ax.spines.values():
        spine.set_color(GRID)
    if ax2:
        ax2.tick_params(axis="y", colors=TEXT_DIM)
        ax2.spines["top"].set_visible(False)


def _finish_fig(fig, buf):
    plt.tight_layout()
    fig.savefig(buf, format="png", facecolor=BG, dpi=150)
    plt.close(fig)
    buf.seek(0)
    return buf


def get_stress_data(land_use: str = ""):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            if land_use:
                sql = """
                    SELECT YEAR(st.SaleDate) AS yr,
                        ROUND(SUM(CASE WHEN st.SalePrice <= 100 THEN 1 ELSE 0 END)*100.0/COUNT(*),2) AS total_stress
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
                        ROUND(SUM(CASE WHEN SalePrice <= 100 THEN 1 ELSE 0 END)*100.0/COUNT(*),2) AS total_stress
                    FROM stlucie_transfers_clean
                    WHERE SaleDate IS NOT NULL AND YEAR(SaleDate) BETWEEN 2009 AND 2025
                    GROUP BY YEAR(SaleDate) ORDER BY yr
                """
                cur.execute(sql)
            return cur.fetchall()
    finally:
        conn.close()


def generate_stress_chart() -> io.BytesIO:
    data = get_stress_data()
    years = [str(r["yr"]) for r in data]
    stress = [float(r["total_stress"]) for r in data]

    fig, ax = plt.subplots(figsize=(10, 6), facecolor=BG)
    ax.bar(years, stress, color=AMBER, alpha=0.7, width=0.6)
    _style_axes(ax)
    ax.set_ylabel("Nominal Transfer %", color=TEXT, fontsize=10)
    ax.yaxis.set_major_formatter(lambda v, pos: f"{v:.0f}%")
    ax.set_title("St. Lucie County \u2014 Market Stress Index", color=TEXT, fontsize=13, fontweight="bold", pad=16)
    buf = io.BytesIO()
    return _finish_fig(fig, buf)


def get_tier_shift_data():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT YEAR(SaleDate) AS yr,
                    SUM(CASE WHEN SalePrice BETWEEN 10000 AND 200000 THEN 1 ELSE 0 END) AS under_200k,
                    SUM(CASE WHEN SalePrice BETWEEN 200001 AND 400000 THEN 1 ELSE 0 END) AS t200_400k,
                    SUM(CASE WHEN SalePrice BETWEEN 400001 AND 600000 THEN 1 ELSE 0 END) AS t400_600k,
                    SUM(CASE WHEN SalePrice BETWEEN 600001 AND 1000000 THEN 1 ELSE 0 END) AS t600k_1m,
                    SUM(CASE WHEN SalePrice BETWEEN 1000001 AND 3000000 THEN 1 ELSE 0 END) AS t1m_3m,
                    SUM(CASE WHEN SalePrice>3000000 AND SalePrice<30000000 THEN 1 ELSE 0 END) AS over_3m,
                    COUNT(CASE WHEN SalePrice>10000 AND SalePrice<30000000 THEN 1 END) AS total
                FROM stlucie_transfers_clean
                WHERE SaleDate IS NOT NULL AND YEAR(SaleDate) BETWEEN 2009 AND 2025 AND SalePrice > 100
                GROUP BY YEAR(SaleDate) ORDER BY yr
            """)
            return cur.fetchall()
    finally:
        conn.close()


def generate_tier_shift_chart() -> io.BytesIO:
    data = get_tier_shift_data()
    years = [str(r["yr"]) for r in data]
    tiers = [
        ("under_200k", "Under $200K", "#2ABFB0"),
        ("t200_400k",  "$200K-$400K", "#10B981"),
        ("t400_600k",  "$400K-$600K", "#C9A84C"),
        ("t600k_1m",   "$600K-$1M",   "#D4A017"),
        ("t1m_3m",     "$1M-$3M",     "#8B5CF6"),
        ("over_3m",    "Over $3M",    "#EF4444"),
    ]
    fig, ax = plt.subplots(figsize=(11, 6), facecolor=BG)
    bottom = [0] * len(years)
    for key, label, color in tiers:
        # MySQL SUM() returns Decimal via pymysql -- must cast to float
        # explicitly before mixing with a float literal, or Python raises
        # "unsupported operand type(s) for *: 'decimal.Decimal' and 'float'"
        pct = [round(float(r[key] or 0) * 100.0 / float(r["total"] or 1), 1) for r in data]
        ax.bar(years, pct, bottom=bottom, label=label, color=color, alpha=0.85, width=0.6)
        bottom = [b + p for b, p in zip(bottom, pct)]
    _style_axes(ax)
    ax.set_ylabel("Share of Transactions", color=TEXT, fontsize=10)
    ax.yaxis.set_major_formatter(lambda v, pos: f"{v:.0f}%")
    ax.set_ylim(0, 100)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.25), ncol=3, facecolor=PANEL,
              edgecolor=GRID, labelcolor=TEXT, fontsize=8)
    ax.set_title("St. Lucie County \u2014 Price Tier Shift (2009\u20132025)", color=TEXT, fontsize=13, fontweight="bold", pad=16)
    buf = io.BytesIO()
    return _finish_fig(fig, buf)


def get_jurisdiction_data():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT COALESCE(NULLIF(TRIM(sl.Jurisdiction),''),'Unincorporated') AS jurisdiction,
                    COUNT(t.id) AS transactions,
                    ROUND(AVG(CASE WHEN t.SalePrice>10000 AND t.SalePrice<30000000 THEN t.SalePrice END),0) AS avg_price
                FROM stlucie_transfers_clean t
                JOIN stlucie_parcels p ON p.PropertyID = t.PropertyID
                LEFT JOIN stlucie_site_location sl ON sl.PropertyID = p.PropertyID
                WHERE t.SaleDate IS NOT NULL AND YEAR(t.SaleDate) BETWEEN 2009 AND 2025
                GROUP BY COALESCE(NULLIF(TRIM(sl.Jurisdiction),''),'Unincorporated')
                ORDER BY transactions DESC LIMIT 10
            """)
            return cur.fetchall()
    finally:
        conn.close()


def generate_jurisdiction_chart() -> io.BytesIO:
    data = get_jurisdiction_data()
    labels = [r["jurisdiction"] for r in data]
    txns = [int(r["transactions"]) for r in data]
    prices = [float(r["avg_price"] or 0) for r in data]

    fig, ax1 = plt.subplots(figsize=(10, 6), facecolor=BG)
    ax2 = ax1.twinx()
    ax1.bar(labels, txns, color=TEAL, alpha=0.5, width=0.5)
    ax2.plot(labels, prices, color=AMBER, linewidth=2.5, marker="o", markersize=7, markerfacecolor=AMBER)
    _style_axes(ax1, ax2)
    ax1.set_ylabel("Transactions", color=TEXT, fontsize=10)
    ax2.set_ylabel("Avg Sale Price ($)", color=AMBER, fontsize=10)
    ax2.yaxis.set_major_formatter(lambda v, pos: f"${v/1000:.0f}K")
    ax1.set_title("St. Lucie County \u2014 Sub-Market by Jurisdiction", color=TEXT, fontsize=13, fontweight="bold", pad=16)
    buf = io.BytesIO()
    return _finish_fig(fig, buf)


def get_vintage_data():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT era, COUNT(*) AS parcels, ROUND(AVG(FinishedArea),0) AS avg_sqft
                FROM (
                    SELECT
                        CASE
                            WHEN YearBuilt<1960 THEN 'Pre-1960'
                            WHEN YearBuilt BETWEEN 1960 AND 1979 THEN '1960-1979'
                            WHEN YearBuilt BETWEEN 1980 AND 1989 THEN '1980-1989'
                            WHEN YearBuilt BETWEEN 1990 AND 1999 THEN '1990-1999'
                            WHEN YearBuilt BETWEEN 2000 AND 2009 THEN '2000-2009'
                            WHEN YearBuilt BETWEEN 2010 AND 2019 THEN '2010-2019'
                            WHEN YearBuilt>=2020 THEN '2020+'
                            ELSE 'Unknown'
                        END AS era,
                        FinishedArea, YearBuilt,
                        ROW_NUMBER() OVER (PARTITION BY PropertyID ORDER BY FinishedArea DESC) AS rn
                    FROM stlucie_building_basics
                    WHERE YearBuilt IS NOT NULL AND YearBuilt>1900 AND YearBuilt<=2025
                ) b
                WHERE rn = 1
                GROUP BY era ORDER BY MIN(YearBuilt)
            """)
            return cur.fetchall()
    finally:
        conn.close()


def generate_vintage_chart() -> io.BytesIO:
    data = get_vintage_data()
    labels = [r["era"] for r in data]
    counts = [int(r["parcels"]) for r in data]
    sqft = [int(r["avg_sqft"] or 0) for r in data]

    fig, ax1 = plt.subplots(figsize=(10, 6), facecolor=BG)
    ax2 = ax1.twinx()
    ax1.bar(labels, counts, color=TEAL, alpha=0.5, width=0.5)
    ax2.plot(labels, sqft, color=AMBER, linewidth=2.5, marker="o", markersize=7, markerfacecolor=AMBER)
    _style_axes(ax1, ax2)
    ax1.set_ylabel("Parcels", color=TEXT, fontsize=10)
    ax2.set_ylabel("Avg Sq Ft", color=AMBER, fontsize=10)
    ax1.set_title("St. Lucie County \u2014 Housing Stock Vintage", color=TEXT, fontsize=13, fontweight="bold", pad=16)
    buf = io.BytesIO()
    return _finish_fig(fig, buf)


def get_liquidity_data():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT YEAR(buy_date) AS yr,
                    ROUND(AVG(hold_days)/365.25,2) AS avg_hold_years,
                    COUNT(*) AS resale_pairs
                FROM stlucie_resale_pairs
                WHERE YEAR(buy_date) BETWEEN 2009 AND 2025
                GROUP BY YEAR(buy_date) ORDER BY yr
            """)
            return cur.fetchall()
    finally:
        conn.close()


def generate_liquidity_chart() -> io.BytesIO:
    data = get_liquidity_data()
    years = [str(r["yr"]) for r in data]
    hold = [float(r["avg_hold_years"]) for r in data]
    pairs = [int(r["resale_pairs"]) for r in data]

    fig, ax1 = plt.subplots(figsize=(10, 6), facecolor=BG)
    ax2 = ax1.twinx()
    ax2.bar(years, pairs, color="#8B5CF6", alpha=0.18, width=0.6)
    ax1.plot(years, hold, color=AMBER, linewidth=2.5, marker="o", markersize=5, markerfacecolor=AMBER)
    _style_axes(ax1, ax2)
    ax1.set_ylabel("Avg Hold Period (years)", color=TEXT, fontsize=10)
    ax2.set_ylabel("Resale Pairs", color=TEXT_DIM, fontsize=10)
    ax1.set_title("St. Lucie County \u2014 The Liquidity Clock", color=TEXT, fontsize=13, fontweight="bold", pad=16)
    buf = io.BytesIO()
    return _finish_fig(fig, buf)


def get_top_grantors():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT Grantor, COUNT(*) AS transactions,
                    ROUND(AVG(CASE WHEN SalePrice>0 THEN SalePrice END),0) AS avg_price,
                    ROUND(SUM(CASE WHEN SalePrice>0 THEN SalePrice ELSE 0 END),0) AS total_volume,
                    MIN(YEAR(SaleDate)) AS first_yr, MAX(YEAR(SaleDate)) AS last_yr
                FROM stlucie_transfers_clean
                WHERE DeedDescription='Warranty Deed' AND SalePrice BETWEEN 50000 AND 30000000
                  AND Grantor IS NOT NULL AND Grantor!=''
                  AND YEAR(SaleDate) BETWEEN 2009 AND 2025
                GROUP BY Grantor HAVING transactions>=10
                ORDER BY transactions DESC LIMIT 15
            """)
            return cur.fetchall()
    finally:
        conn.close()


def get_grantors_message() -> str:
    """Grantors are tabular/text-heavy -- a formatted HTML list reads
    better in Telegram than trying to cram a table into a chart image."""
    data = get_top_grantors()
    if not data:
        return "No grantor data available."
    medals = ["\U0001F947", "\U0001F948", "\U0001F949"]
    lines = ["<b>St. Lucie County \u2014 Top Grantor Intelligence</b>", ""]
    for i, r in enumerate(data):
        rank = medals[i] if i < 3 else f"{i+1}."
        vol_m = float(r["total_volume"]) / 1e6
        lines.append(
            f"{rank} <b>{r['Grantor']}</b>\n"
            f"    {int(r['transactions'])} sales \u00b7 avg ${float(r['avg_price'] or 0):,.0f} \u00b7 ${vol_m:.1f}M total \u00b7 {r['first_yr']}-{r['last_yr']}"
        )
    return "\n".join(lines)
