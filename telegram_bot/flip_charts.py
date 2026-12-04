"""
Martin County Flip Velocity Tracker, mirroring www/treasure_fliptracker/api/
(stats.php, records.php, detail.php). Uses the existing martin_flip_pairs
table directly -- same one Liquidity Clock already validated as comprehensive.
"""
import io
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from db import get_connection

BG = "#060D1A"
PANEL = "#0B1525"
TEAL = "#1DA88A"
AMBER = "#C9A84C"
RED = "#EF4444"
GREEN = "#10B981"
TEXT = "#EDF2F7"
TEXT_DIM = "#5C7088"
GRID = "#1A2E4A"


def _style_axes(ax):
    ax.set_facecolor(BG)
    ax.tick_params(axis="x", colors=TEXT_DIM, rotation=30)
    ax.tick_params(axis="y", colors=TEXT_DIM)
    ax.grid(color=GRID, linewidth=0.5, alpha=0.6)
    ax.set_axisbelow(True)
    for spine in ax.spines.values():
        spine.set_color(GRID)


def _finish_fig(fig, buf):
    plt.tight_layout()
    fig.savefig(buf, format="png", facecolor=BG, dpi=150)
    plt.close(fig)
    buf.seek(0)
    return buf


def get_flip_stats(year_from: int = 2020):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    COUNT(*) AS total_flips,
                    COUNT(DISTINCT ParcelID) AS unique_parcels,
                    ROUND(AVG(gain_pct),1) AS avg_gain_pct,
                    ROUND(AVG(dollar_gain),0) AS avg_dollar_gain,
                    ROUND(AVG(hold_days),0) AS avg_hold_days,
                    SUM(CASE WHEN sell_price > buy_price THEN 1 ELSE 0 END) AS profitable_flips,
                    ROUND(SUM(dollar_gain),0) AS total_value_created
                FROM martin_flip_pairs
                WHERE YEAR(buy_date) >= %s
            """, (year_from,))
            stats = cur.fetchone()

            cur.execute("""
                SELECT
                    CASE
                        WHEN gain_pct < 0   THEN 'Loss'
                        WHEN gain_pct < 10  THEN '0-10%%'
                        WHEN gain_pct < 25  THEN '10-25%%'
                        WHEN gain_pct < 50  THEN '25-50%%'
                        WHEN gain_pct < 100 THEN '50-100%%'
                        ELSE '100%%+'
                    END AS gain_bucket,
                    COUNT(*) AS cnt
                FROM martin_flip_pairs
                WHERE YEAR(buy_date) >= %s
                GROUP BY gain_bucket
                ORDER BY FIELD(gain_bucket,'Loss','0-10%%','10-25%%','25-50%%','50-100%%','100%%+')
            """, (year_from,))
            gain_dist = cur.fetchall()

            cur.execute("""
                SELECT
                    CASE
                        WHEN hold_days < 90   THEN '< 3mo'
                        WHEN hold_days < 180  THEN '3-6mo'
                        WHEN hold_days < 365  THEN '6-12mo'
                        WHEN hold_days < 730  THEN '1-2yr'
                        WHEN hold_days < 1460 THEN '2-4yr'
                        ELSE '4yr+'
                    END AS hold_bucket,
                    COUNT(*) AS cnt
                FROM martin_flip_pairs
                WHERE YEAR(buy_date) >= %s
                GROUP BY hold_bucket
                ORDER BY FIELD(hold_bucket,'< 3mo','3-6mo','6-12mo','1-2yr','2-4yr','4yr+')
            """, (year_from,))
            hold_dist = cur.fetchall()

            cur.execute("""
                SELECT YEAR(buy_date) AS buy_year, COUNT(*) AS flips,
                    ROUND(AVG(gain_pct),1) AS avg_gain
                FROM martin_flip_pairs
                WHERE YEAR(buy_date) >= %s
                GROUP BY buy_year ORDER BY buy_year
            """, (year_from,))
            by_year = cur.fetchall()

            return stats, gain_dist, hold_dist, by_year
    finally:
        conn.close()


def get_flip_summary_caption(year_from: int = 2020) -> str:
    stats, *_ = get_flip_stats(year_from)
    if not stats or not stats["total_flips"]:
        return "No flip data available."
    total = int(stats["total_flips"])
    profitable = int(stats["profitable_flips"] or 0)
    profitable_pct = round(profitable * 100.0 / total, 1) if total else 0
    return (
        f"<b>Martin County \u2014 Flip Velocity Tracker</b>\n"
        f"<i>Since {year_from}</i>\n\n"
        f"Total flips: <b>{total:,}</b>\n"
        f"Profitable: <b>{profitable_pct}%</b> ({profitable:,} of {total:,})\n"
        f"Avg gain: <b>{float(stats['avg_gain_pct'] or 0):.1f}%</b> "
        f"(${float(stats['avg_dollar_gain'] or 0):,.0f})\n"
        f"Avg hold time: <b>{float(stats['avg_hold_days'] or 0):.0f} days</b>\n"
        f"Total value created: <b>${float(stats['total_value_created'] or 0):,.0f}</b>"
    )


def generate_flip_stats_chart(year_from: int = 2020) -> io.BytesIO:
    """Three-panel figure: gain distribution, hold-time distribution, flips-per-year trend."""
    _, gain_dist, hold_dist, by_year = get_flip_stats(year_from)

    fig, axes = plt.subplots(1, 3, figsize=(16, 5.5), facecolor=BG)

    # Panel 1: gain distribution
    ax = axes[0]
    labels = [r["gain_bucket"] for r in gain_dist]
    counts = [int(r["cnt"]) for r in gain_dist]
    colors = [RED if l == "Loss" else TEAL for l in labels]
    ax.bar(labels, counts, color=colors, alpha=0.8)
    _style_axes(ax)
    ax.set_title("Gain Distribution", color=TEXT, fontsize=11, fontweight="bold")

    # Panel 2: hold time distribution
    ax = axes[1]
    labels = [r["hold_bucket"] for r in hold_dist]
    counts = [int(r["cnt"]) for r in hold_dist]
    ax.bar(labels, counts, color=AMBER, alpha=0.8)
    _style_axes(ax)
    ax.set_title("Hold Time Distribution", color=TEXT, fontsize=11, fontweight="bold")

    # Panel 3: flips per year + avg gain trend
    ax = axes[2]
    ax2 = ax.twinx()
    years = [str(r["buy_year"]) for r in by_year]
    flips = [int(r["flips"]) for r in by_year]
    gains = [float(r["avg_gain"] or 0) for r in by_year]
    ax.bar(years, flips, color=TEAL, alpha=0.4)
    ax2.plot(years, gains, color=AMBER, linewidth=2, marker="o", markersize=4)
    _style_axes(ax)
    ax2.tick_params(axis="y", colors=TEXT_DIM)
    ax2.spines["top"].set_visible(False)
    ax.set_title("Flips per Year (bars) & Avg Gain % (line)", color=TEXT, fontsize=11, fontweight="bold")

    fig.suptitle(f"Martin County Flip Velocity \u2014 Since {year_from}", color=TEXT, fontsize=14, fontweight="bold")
    buf = io.BytesIO()
    return _finish_fig(fig, buf)


def get_top_flippers_message(limit: int = 15) -> str:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT buyer, COUNT(*) AS flip_count,
                    ROUND(AVG(gain_pct),1) AS avg_gain_pct,
                    ROUND(SUM(dollar_gain),0) AS total_gain,
                    ROUND(AVG(hold_days)) AS avg_hold_days
                FROM martin_flip_pairs
                WHERE buyer IS NOT NULL AND buyer != ''
                GROUP BY buyer
                HAVING flip_count >= 2
                ORDER BY flip_count DESC, total_gain DESC
                LIMIT %s
            """, (limit,))
            data = cur.fetchall()
    finally:
        conn.close()

    if not data:
        return "No repeat flippers found."
    medals = ["\U0001F947", "\U0001F948", "\U0001F949"]
    lines = ["<b>Martin County \u2014 Top Flippers</b>", ""]
    for i, r in enumerate(data):
        rank = medals[i] if i < 3 else f"{i+1}."
        lines.append(
            f"{rank} <b>{r['buyer']}</b>\n"
            f"    {int(r['flip_count'])} flips \u00b7 avg gain {float(r['avg_gain_pct'] or 0):.1f}% \u00b7 "
            f"${float(r['total_gain'] or 0):,.0f} total \u00b7 avg hold {float(r['avg_hold_days'] or 0):.0f}d"
        )
    return "\n".join(lines)


def search_flip_buyer(name_query: str):
    """Returns (status, data) where status is 'found', 'ambiguous', or 'none'."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT DISTINCT buyer FROM martin_flip_pairs
                WHERE buyer LIKE %s LIMIT 11
            """, (f"%{name_query}%",))
            matches = [r["buyer"] for r in cur.fetchall()]

            if len(matches) == 0:
                return "none", None
            if len(matches) > 1:
                return "ambiguous", matches[:10]

            buyer = matches[0]
            cur.execute("""
                SELECT COUNT(*) AS flip_count,
                    ROUND(AVG(gain_pct), 1) AS avg_gain_pct,
                    ROUND(SUM(dollar_gain), 0) AS total_gain,
                    ROUND(AVG(hold_days)) AS avg_hold_days
                FROM martin_flip_pairs WHERE buyer = %s
            """, (buyer,))
            summary = cur.fetchone()

            cur.execute("""
                SELECT ParcelID, seller, buy_date, sell_date, buy_price, sell_price, dollar_gain, gain_pct, hold_days
                FROM martin_flip_pairs WHERE buyer = %s
                ORDER BY sell_date DESC LIMIT 10
            """, (buyer,))
            flips = cur.fetchall()

            return "found", {"buyer": buyer, "summary": summary, "flips": flips}
    finally:
        conn.close()


def format_buyer_lookup_message(buyer: str, summary: dict, flips: list) -> str:
    lines = [f"<b>Flip History \u2014 {buyer}</b>", ""]
    lines.append(
        f"{int(summary['flip_count'])} flips \u00b7 avg gain {float(summary['avg_gain_pct'] or 0):.1f}% \u00b7 "
        f"${float(summary['total_gain'] or 0):,.0f} total gain \u00b7 avg hold {float(summary['avg_hold_days'] or 0):.0f}d\n"
    )
    lines.append("<b>Recent flips:</b>")
    for f in flips:
        gain_pct = float(f["gain_pct"] or 0)
        sign = "+" if gain_pct >= 0 else ""
        lines.append(
            f"\u2022 Parcel {f['ParcelID']}: bought ${float(f['buy_price'] or 0):,.0f}, "
            f"sold ${float(f['sell_price'] or 0):,.0f} ({sign}{gain_pct:.1f}%, {f['hold_days']}d hold)"
        )
    return "\n".join(lines)
