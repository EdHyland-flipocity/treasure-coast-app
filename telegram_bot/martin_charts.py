"""
Martin County chart generators, mirroring www/martin_report/api/data.php.
Unlike St. Lucie, Martin needs no sentinel-price exclusion, no bulk-sale
dedup, and no 2009 data floor -- 1997-2025 is reliable throughout.
Liquidity reuses the existing martin_flip_pairs table directly (confirmed
comprehensive: real losses, hold times 1-4109 days, not filtered to
short-term flips only).
"""
import io
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from db import get_connection

BG = "#060D1A"
PANEL = "#0B1525"
TEAL = "#1DA88A"   # Martin's own accent (distinct from St. Lucie's teal)
AMBER = "#C9A84C"
TEXT = "#EDF2F7"
TEXT_DIM = "#5C7088"
GRID = "#1A2E4A"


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


# ── 1. Price cycle ────────────────────────────────────────
def get_price_cycle_data(land_use: str = "", year_min: int = 1997):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            if land_use:
                sql = """
                    SELECT YEAR(mt.SaleDate) AS yr,
                        COUNT(*) AS transactions,
                        ROUND(AVG(CASE WHEN mt.SalePrice>10000 AND mt.SalePrice<30000000 THEN mt.SalePrice END),0) AS avg_price,
                        ROUND(SUM(CASE WHEN mt.SalePrice <= 100 THEN 1 ELSE 0 END)*100.0/COUNT(*),2) AS stress_index
                    FROM martin_transfers mt
                    JOIN martin_parcels mp_lu ON mp_lu.PropertyID = mt.PropertyID
                    WHERE mt.SaleDate IS NOT NULL AND YEAR(mt.SaleDate) BETWEEN %s AND 2025
                    AND mp_lu.LandUseCodeDescription = %s
                    GROUP BY YEAR(mt.SaleDate) ORDER BY yr
                """
                cur.execute(sql, (year_min, land_use))
            else:
                sql = """
                    SELECT YEAR(SaleDate) AS yr,
                        COUNT(*) AS transactions,
                        ROUND(AVG(CASE WHEN SalePrice>10000 AND SalePrice<30000000 THEN SalePrice END),0) AS avg_price,
                        ROUND(SUM(CASE WHEN SalePrice <= 100 THEN 1 ELSE 0 END)*100.0/COUNT(*),2) AS stress_index
                    FROM martin_transfers
                    WHERE SaleDate IS NOT NULL AND YEAR(SaleDate) BETWEEN %s AND 2025
                    GROUP BY YEAR(SaleDate) ORDER BY yr
                """
                cur.execute(sql, (year_min,))
            return cur.fetchall()
    finally:
        conn.close()


def generate_price_cycle_chart(land_use: str = "", year_min: int = 1997) -> io.BytesIO:
    data = get_price_cycle_data(land_use, year_min)
    years = [str(r["yr"]) for r in data]
    prices = [float(r["avg_price"]) if r["avg_price"] else 0 for r in data]
    volumes = [int(r["transactions"]) for r in data]

    fig, ax1 = plt.subplots(figsize=(10, 6), facecolor=BG)
    ax1.set_facecolor(BG)
    ax2 = ax1.twinx()
    ax2.bar(years, volumes, color=TEAL, alpha=0.18, width=0.6)
    ax2.set_ylabel("Transactions", color=TEXT_DIM, fontsize=10)
    ax2.tick_params(axis="y", colors=TEXT_DIM)
    ax2.spines["top"].set_visible(False)

    ax1.plot(years, prices, color=TEAL, linewidth=2.5, marker="o", markersize=4,
              markerfacecolor=TEAL, zorder=10)
    ax1.set_ylabel("Avg Sale Price ($)", color=TEXT, fontsize=10)
    ax1.tick_params(axis="x", colors=TEXT_DIM, rotation=45)
    ax1.tick_params(axis="y", colors=TEXT_DIM)
    ax1.yaxis.set_major_formatter(lambda v, pos: f"${v/1000:.0f}K" if v < 1e6 else f"${v/1e6:.1f}M")
    ax1.grid(color=GRID, linewidth=0.5, alpha=0.6)
    ax1.set_axisbelow(True)
    for spine in ax1.spines.values():
        spine.set_color(GRID)

    title = f"Martin County \u2014 Market Cycle ({year_min}\u20132025)"
    if land_use:
        title += f"\n{land_use}"
    ax1.set_title(title, color=TEXT, fontsize=13, fontweight="bold", pad=16)

    buf = io.BytesIO()
    return _finish_fig(fig, buf)


def get_summary_caption(land_use: str = "", display_label: str = "", year_min: int = 1997, is_free_tier: bool = False) -> str:
    data = get_price_cycle_data(land_use, year_min)
    if not data:
        return "No data available."
    latest = data[-1]
    total_txns = sum(int(r["transactions"]) for r in data)
    label = display_label or land_use or "All Property Types"
    caption = (
        f"<b>Martin County \u2014 {label}</b>\n\n"
        f"Latest avg price ({latest['yr']}): <b>${float(latest['avg_price'] or 0):,.0f}</b>\n"
        f"Total transactions ({year_min}-2025): <b>{total_txns:,}</b>\n"
        f"Years covered: {year_min}-2025"
    )
    if is_free_tier:
        caption += "\n\n<i>Free tier: last 3 years, limited filters. /supporter or /founding unlocks full 1997-2025 history + all filters.</i>"
    return caption


# ── 2. Stress index (price-based, consistent w/ St. Lucie method) ──
def generate_stress_chart() -> io.BytesIO:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT YEAR(SaleDate) AS yr,
                    ROUND(SUM(CASE WHEN SalePrice <= 100 THEN 1 ELSE 0 END)*100.0/COUNT(*),2) AS total_stress
                FROM martin_transfers
                WHERE SaleDate IS NOT NULL AND YEAR(SaleDate) BETWEEN 1997 AND 2025
                GROUP BY YEAR(SaleDate) ORDER BY yr
            """)
            data = cur.fetchall()
    finally:
        conn.close()

    years = [str(r["yr"]) for r in data]
    stress = [float(r["total_stress"]) for r in data]
    fig, ax = plt.subplots(figsize=(11, 6), facecolor=BG)
    ax.bar(years, stress, color=AMBER, alpha=0.7, width=0.6)
    _style_axes(ax)
    ax.set_ylabel("Nominal Transfer %", color=TEXT, fontsize=10)
    ax.yaxis.set_major_formatter(lambda v, pos: f"{v:.0f}%")
    ax.set_title("Martin County \u2014 Market Stress Index", color=TEXT, fontsize=13, fontweight="bold", pad=16)
    buf = io.BytesIO()
    return _finish_fig(fig, buf)


# ── 3. Price tier shift ──────────────────────────────────
def generate_tier_shift_chart() -> io.BytesIO:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT YEAR(SaleDate) AS yr,
                    SUM(CASE WHEN SalePrice BETWEEN 10000  AND 200000  THEN 1 ELSE 0 END) AS under_200k,
                    SUM(CASE WHEN SalePrice BETWEEN 200001 AND 400000  THEN 1 ELSE 0 END) AS t200_400k,
                    SUM(CASE WHEN SalePrice BETWEEN 400001 AND 600000  THEN 1 ELSE 0 END) AS t400_600k,
                    SUM(CASE WHEN SalePrice BETWEEN 600001 AND 1000000 THEN 1 ELSE 0 END) AS t600k_1m,
                    SUM(CASE WHEN SalePrice BETWEEN 1000001 AND 3000000 THEN 1 ELSE 0 END) AS t1m_3m,
                    SUM(CASE WHEN SalePrice>3000000 AND SalePrice<30000000 THEN 1 ELSE 0 END) AS over_3m,
                    COUNT(CASE WHEN SalePrice>10000 AND SalePrice<30000000 THEN 1 END) AS total
                FROM martin_transfers
                WHERE SaleDate IS NOT NULL AND YEAR(SaleDate) BETWEEN 2000 AND 2025 AND SalePrice > 100
                GROUP BY YEAR(SaleDate) ORDER BY yr
            """)
            data = cur.fetchall()
    finally:
        conn.close()

    years = [str(r["yr"]) for r in data]
    tiers = [
        ("under_200k", "Under $200K", "#2ABFB0"), ("t200_400k", "$200K-$400K", "#10B981"),
        ("t400_600k", "$400K-$600K", "#C9A84C"), ("t600k_1m", "$600K-$1M", "#D4A017"),
        ("t1m_3m", "$1M-$3M", "#8B5CF6"), ("over_3m", "Over $3M", "#EF4444"),
    ]
    fig, ax = plt.subplots(figsize=(11, 6), facecolor=BG)
    bottom = [0] * len(years)
    for key, label, color in tiers:
        pct = [round(float(r[key] or 0) * 100.0 / float(r["total"] or 1), 1) for r in data]
        ax.bar(years, pct, bottom=bottom, label=label, color=color, alpha=0.85, width=0.6)
        bottom = [b + p for b, p in zip(bottom, pct)]
    _style_axes(ax)
    ax.set_ylabel("Share of Transactions", color=TEXT, fontsize=10)
    ax.yaxis.set_major_formatter(lambda v, pos: f"{v:.0f}%")
    ax.set_ylim(0, 100)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.25), ncol=3, facecolor=PANEL,
              edgecolor=GRID, labelcolor=TEXT, fontsize=8)
    ax.set_title("Martin County \u2014 Price Tier Shift (2000\u20132025)", color=TEXT, fontsize=13, fontweight="bold", pad=16)
    buf = io.BytesIO()
    return _finish_fig(fig, buf)


# ── 4. Jurisdiction ───────────────────────────────────────
def generate_jurisdiction_chart() -> io.BytesIO:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT COALESCE(NULLIF(TRIM(p.Jurisdiction),''),'Unincorporated') AS jurisdiction,
                    COUNT(t.id) AS transactions,
                    ROUND(AVG(CASE WHEN t.SalePrice>10000 AND t.SalePrice<30000000 THEN t.SalePrice END),0) AS avg_price
                FROM martin_transfers t
                JOIN martin_parcels p ON p.PropertyID=t.PropertyID
                WHERE t.SaleDate IS NOT NULL AND YEAR(t.SaleDate) BETWEEN 2000 AND 2025
                GROUP BY COALESCE(NULLIF(TRIM(p.Jurisdiction),''),'Unincorporated')
                ORDER BY transactions DESC LIMIT 10
            """)
            data = cur.fetchall()
    finally:
        conn.close()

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
    ax1.set_title("Martin County \u2014 Sub-Market by Jurisdiction", color=TEXT, fontsize=13, fontweight="bold", pad=16)
    buf = io.BytesIO()
    return _finish_fig(fig, buf)


# ── 5. CRA district history (Martin-only, no St. Lucie equivalent) ──
def generate_cra_chart() -> io.BytesIO:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT TaxYear AS yr, CRADescription AS district,
                    ROUND(SUM(TaxableValue),0) AS total_taxable
                FROM martin_cra_history
                WHERE TaxYear BETWEEN 1997 AND 2025 AND TaxableValue IS NOT NULL
                GROUP BY TaxYear, CRADescription ORDER BY yr, district
            """)
            data = cur.fetchall()
    finally:
        conn.close()

    dist_map = {}
    for r in data:
        d = r["district"] or "Unknown"
        dist_map.setdefault(d, {})[r["yr"]] = float(r["total_taxable"]) / 1e6
    years = sorted({r["yr"] for r in data})
    palette = ["#1DA88A", "#E8506A", "#2ABFB0", "#C9A84C", "#8B5CF6", "#10B981", "#D4A017", "#EF4444"]

    fig, ax = plt.subplots(figsize=(11, 6), facecolor=BG)
    for i, (dist, vals) in enumerate(list(dist_map.items())[:8]):
        series = [vals.get(y, 0) for y in years]
        ax.plot([str(y) for y in years], series, label=dist, color=palette[i % len(palette)], linewidth=2, marker="o", markersize=2)
    _style_axes(ax)
    ax.set_ylabel("Taxable Value ($M)", color=TEXT, fontsize=10)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.25), ncol=3, facecolor=PANEL,
              edgecolor=GRID, labelcolor=TEXT, fontsize=7)
    ax.set_title("Martin County \u2014 CRA District Taxable Value (1997\u20132025)", color=TEXT, fontsize=13, fontweight="bold", pad=16)
    buf = io.BytesIO()
    return _finish_fig(fig, buf)


# ── 6. Building vintage (existing martin_parcel_structure table) ──
def generate_vintage_chart() -> io.BytesIO:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT CASE
                        WHEN YearBuilt<1960              THEN 'Pre-1960'
                        WHEN YearBuilt BETWEEN 1960 AND 1979 THEN '1960-1979'
                        WHEN YearBuilt BETWEEN 1980 AND 1989 THEN '1980-1989'
                        WHEN YearBuilt BETWEEN 1990 AND 1999 THEN '1990-1999'
                        WHEN YearBuilt BETWEEN 2000 AND 2009 THEN '2000-2009'
                        WHEN YearBuilt BETWEEN 2010 AND 2019 THEN '2010-2019'
                        WHEN YearBuilt>=2020              THEN '2020+'
                        ELSE 'Unknown'
                       END AS era,
                    COUNT(*) AS parcels,
                    ROUND(AVG(TotalFinishedArea),0) AS avg_sqft
                FROM martin_parcel_structure
                WHERE YearBuilt IS NOT NULL AND YearBuilt>1900 AND YearBuilt<=2025
                GROUP BY era ORDER BY MIN(YearBuilt)
            """)
            data = cur.fetchall()
    finally:
        conn.close()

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
    ax1.set_title("Martin County \u2014 Housing Stock Vintage", color=TEXT, fontsize=13, fontweight="bold", pad=16)
    buf = io.BytesIO()
    return _finish_fig(fig, buf)


# ── 7. Liquidity (reuses existing martin_flip_pairs, confirmed comprehensive) ──
def generate_liquidity_chart() -> io.BytesIO:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT YEAR(buy_date) AS yr,
                    ROUND(AVG(hold_days)/365.25,2) AS avg_hold_years,
                    COUNT(*) AS resale_pairs
                FROM martin_flip_pairs
                WHERE YEAR(buy_date) BETWEEN 1997 AND 2025
                GROUP BY YEAR(buy_date) ORDER BY yr
            """)
            data = cur.fetchall()
    finally:
        conn.close()

    years = [str(r["yr"]) for r in data]
    hold = [float(r["avg_hold_years"]) for r in data]
    pairs = [int(r["resale_pairs"]) for r in data]
    fig, ax1 = plt.subplots(figsize=(10, 6), facecolor=BG)
    ax2 = ax1.twinx()
    ax2.bar(years, pairs, color="#8B5CF6", alpha=0.18, width=0.6)
    ax1.plot(years, hold, color=AMBER, linewidth=2.5, marker="o", markersize=4, markerfacecolor=AMBER)
    _style_axes(ax1, ax2)
    ax1.set_ylabel("Avg Hold Period (years)", color=TEXT, fontsize=10)
    ax2.set_ylabel("Resale Pairs", color=TEXT_DIM, fontsize=10)
    ax1.set_title("Martin County \u2014 The Liquidity Clock", color=TEXT, fontsize=13, fontweight="bold", pad=16)
    buf = io.BytesIO()
    return _finish_fig(fig, buf)


# ── 8. Top grantors ───────────────────────────────────────
def get_grantors_message() -> str:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT Grantor, COUNT(*) AS transactions,
                    ROUND(AVG(CASE WHEN SalePrice>0 THEN SalePrice END),0) AS avg_price,
                    ROUND(SUM(CASE WHEN SalePrice>0 THEN SalePrice ELSE 0 END),0) AS total_volume,
                    MIN(YEAR(SaleDate)) AS first_yr, MAX(YEAR(SaleDate)) AS last_yr
                FROM martin_transfers
                WHERE DeedType='WD' AND SalePrice BETWEEN 50000 AND 30000000
                  AND Grantor IS NOT NULL AND Grantor!=''
                  AND YEAR(SaleDate) BETWEEN 2000 AND 2025
                GROUP BY Grantor HAVING transactions>=10
                ORDER BY transactions DESC LIMIT 15
            """)
            data = cur.fetchall()
    finally:
        conn.close()

    if not data:
        return "No grantor data available."
    medals = ["\U0001F947", "\U0001F948", "\U0001F949"]
    lines = ["<b>Martin County \u2014 Top Grantor Intelligence</b>", ""]
    for i, r in enumerate(data):
        rank = medals[i] if i < 3 else f"{i+1}."
        vol_m = float(r["total_volume"]) / 1e6
        lines.append(
            f"{rank} <b>{r['Grantor']}</b>\n"
            f"    {int(r['transactions'])} sales \u00b7 avg ${float(r['avg_price'] or 0):,.0f} \u00b7 ${vol_m:.1f}M total \u00b7 {r['first_yr']}-{r['last_yr']}"
        )
    return "\n".join(lines)
