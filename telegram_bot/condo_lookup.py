"""
Condo Building Dashboard core lookup, ported from www/condo_dashboard/api/data.php.
Faithfully mirrors the validated SQL from this session's earlier work,
including the SiteAddress multi-building fix and the Fannie Mae
concentration threshold correction (20% for 21+ units, 2-unit cap for
5-20 unit buildings).
"""
import io
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from db import get_connection
from datetime import datetime, date, timedelta

BG = "#060D1A"
TEAL = "#2ABFB0"
AMBER = "#D4A017"
TEXT = "#EDF2F7"
TEXT_DIM = "#5C7088"
GRID = "#1A2E4A"

EXCLUDED_OWNER_NAMES = {
    'RESIDENT', 'OCCUPANT', 'UNKNOWN', 'VACANT',
    'PROPERTY OWNER', 'CURRENT OWNER', 'HOMEOWNER',
}


def search_condo_buildings(query: str, county: str = None):
    """county: None (both), 'Martin', or 'St. Lucie'"""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            results = []
            if county in (None, "Martin"):
                cur.execute("""
                    SELECT SubdivisionDescription as name, SiteAddress as address, SitusCity as city,
                        COUNT(*) as unit_count, 'Martin' as county
                    FROM martin_parcels
                    WHERE LandUseCode = '0400' AND SubdivisionDescription LIKE %s
                    GROUP BY SubdivisionDescription, SiteAddress, SitusCity
                    HAVING unit_count >= 5
                """, (f"%{query}%",))
                results += cur.fetchall()
            if county in (None, "St. Lucie"):
                cur.execute("""
                    SELECT p.SubdivisionName as name, MIN(p.SiteAddress) as address, MIN(sl.Jurisdiction) as city,
                        COUNT(*) as unit_count, 'St. Lucie' as county
                    FROM stlucie_parcels p
                    LEFT JOIN stlucie_site_location sl ON sl.PropertyID = p.PropertyID
                    WHERE p.LandUse = '0400' AND p.SubdivisionName LIKE %s
                    GROUP BY p.SubdivisionName
                    HAVING unit_count >= 5
                """, (f"%{query}%",))
                results += cur.fetchall()
            results.sort(key=lambda r: -r["unit_count"])
            return results[:15]
    finally:
        conn.close()


def _group_owners(rows, name_key_first, name_key_last, addr_key):
    """Shared owner-grouping heuristic: blank first name = entity (grouped
    by last name alone); otherwise individual (grouped by name + mailing
    address). Excludes known placeholder names exactly, per Lesson #12."""
    groups = {}
    for r in rows:
        first = (r.get(name_key_first) or "").strip()
        last = (r.get(name_key_last) or "").strip()
        if first.upper() in EXCLUDED_OWNER_NAMES or last.upper() in EXCLUDED_OWNER_NAMES:
            continue
        if first == "":
            if last == "":
                continue
            key = f"ENT::{last.upper()}"
            display = last
        else:
            if last == "":
                continue
            addr = (r.get(addr_key) or "").strip()
            if addr == "":
                continue
            key = f"IND::{first.upper()}|{last.upper()}|{addr.upper()}"
            display = f"{first} {last}"
        if key not in groups:
            groups[key] = {"display": display, "units": 0}
        groups[key]["units"] += 1
    return groups


def _warrantability_check(total_units: int, top_owner_units: int):
    if total_units >= 21:
        threshold_pct = 20
        pct = round(top_owner_units * 100.0 / total_units, 1) if total_units else 0
        at_risk = pct > threshold_pct
        return {"basis": "percentage", "threshold": f"{threshold_pct}% of units", "value": f"{pct}%", "at_risk": at_risk}
    else:
        threshold_units = 2
        at_risk = top_owner_units > threshold_units
        return {"basis": "unit cap", "threshold": f"{threshold_units} units (5-20 unit building rule)", "value": f"{top_owner_units} units", "at_risk": at_risk}


def get_condo_building_detail(name: str, county: str, address: str):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            if county == "St. Lucie":
                cur.execute("""
                    SELECT COUNT(DISTINCT p.PropertyID) as total_units,
                        COUNT(DISTINCT CASE WHEN e.Exemption IN ('0500','0509','0550','0565','0600','0700','0750','0800') THEN p.PropertyID END) as homestead_units
                    FROM stlucie_parcels p
                    LEFT JOIN stlucie_exemptions e ON e.PropertyID = p.PropertyID
                    WHERE p.SubdivisionName = %s AND p.LandUse = '0400' AND p.SiteAddress = %s
                """, (name, address))
                occupancy = cur.fetchone()

                cur.execute("""
                    SELECT COUNT(DISTINCT p.PropertyID) as total_units,
                        COUNT(DISTINCT CASE WHEN o.StateProvince IS NOT NULL AND o.StateProvince != '' AND o.StateProvince != 'FL' THEN p.PropertyID END) as out_of_state_units
                    FROM stlucie_parcels p
                    LEFT JOIN stlucie_owners o ON o.PropertyID = p.PropertyID AND o.IsPrimaryFlag = 'True'
                    WHERE p.SubdivisionName = %s AND p.LandUse = '0400' AND p.SiteAddress = %s
                """, (name, address))
                absentee = cur.fetchone()

                cur.execute("""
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
                price_trend = cur.fetchall()

                cur.execute("""
                    SELECT o.OwnerFirstName, o.OwnerLastName, o.Street1 as MailAddress
                    FROM stlucie_parcels p
                    JOIN stlucie_owners o ON o.PropertyID = p.PropertyID AND o.IsPrimaryFlag = 'True'
                    WHERE p.SubdivisionName = %s AND p.LandUse = '0400' AND p.SiteAddress = %s
                """, (name, address))
                owner_rows = cur.fetchall()

            else:  # Martin
                cur.execute("""
                    SELECT COUNT(DISTINCT p.PropertyID) as total_units,
                        COUNT(DISTINCT e.PropertyID) as homestead_units
                    FROM martin_parcels p
                    LEFT JOIN martin_exemptions e
                        ON e.PropertyID = p.PropertyID AND e.Exemption = '01'
                        AND e.YearID = (SELECT MAX(YearID) FROM martin_exemptions)
                    WHERE p.SubdivisionDescription = %s AND p.LandUseCode = '0400' AND p.SiteAddress = %s
                """, (name, address))
                occupancy = cur.fetchone()

                cur.execute("""
                    SELECT COUNT(DISTINCT p.PropertyID) as total_units,
                        COUNT(DISTINCT CASE WHEN pm.MailState IS NOT NULL AND pm.MailState != 'FL' THEN p.PropertyID END) as out_of_state_units
                    FROM martin_parcels p
                    LEFT JOIN martin_parcel_mailing pm ON pm.PropertyID = p.PropertyID
                    WHERE p.SubdivisionDescription = %s AND p.LandUseCode = '0400' AND p.SiteAddress = %s
                """, (name, address))
                absentee = cur.fetchone()

                cur.execute("""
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
                price_trend = cur.fetchall()

                cur.execute("""
                    SELECT o.OwnerFirstName, o.OwnerLastName, pm.MailAddress
                    FROM martin_parcels p
                    JOIN martin_owners o ON o.PropertyID = p.PropertyID AND o.IsPrimaryFlag = '1'
                    LEFT JOIN martin_parcel_mailing pm ON pm.PropertyID = p.PropertyID
                    WHERE p.SubdivisionDescription = %s AND p.LandUseCode = '0400' AND p.SiteAddress = %s
                """, (name, address))
                owner_rows = cur.fetchall()

            groups = _group_owners(owner_rows, "OwnerFirstName", "OwnerLastName", "MailAddress")
            total_units = int(occupancy["total_units"] or 0)
            top_owner_units = max((g["units"] for g in groups.values()), default=0)
            top_owner_name = next((g["display"] for g in groups.values() if g["units"] == top_owner_units), None)
            warrant = _warrantability_check(total_units, top_owner_units)

            valid_prices = [(r["yr"], float(r["avg_price"])) for r in price_trend if r["avg_price"]]
            latest_price = valid_prices[-1][1] if valid_prices else None
            latest_yr = valid_prices[-1][0] if valid_prices else None
            price_5yr_ago = None
            if len(valid_prices) >= 2:
                target_yr = latest_yr - 5
                past = [p for y, p in valid_prices if y <= target_yr]
                price_5yr_ago = past[-1] if past else valid_prices[0][1]
            change_pct = None
            if latest_price and price_5yr_ago and price_5yr_ago > 0:
                change_pct = round((latest_price - price_5yr_ago) / price_5yr_ago * 100, 1)

            homestead = int(occupancy["homestead_units"] or 0)
            out_of_state = int(absentee["out_of_state_units"] or 0)

            return {
                "name": name, "county": county, "address": address,
                "price_trend": price_trend,
                "total_units": total_units,
                "owner_occupied_pct": round(homestead * 100.0 / total_units, 1) if total_units else 0,
                "investor_pct": round((total_units - homestead) * 100.0 / total_units, 1) if total_units else 0,
                "out_of_state_pct": round(out_of_state * 100.0 / total_units, 1) if total_units else 0,
                "latest_price": latest_price, "latest_yr": latest_yr, "change_5yr_pct": change_pct,
                "top_owner_name": top_owner_name, "top_owner_units": top_owner_units,
                "warrantable": not warrant["at_risk"], "warrant_detail": warrant,
            }
    finally:
        conn.close()


def format_building_message(d: dict) -> str:
    warrant_icon = "\u2705" if d["warrantable"] else "\u26a0\ufe0f"
    warrant_text = (
        f"Warrantable: largest owner"
        + (f" ({d['top_owner_name']})" if d["top_owner_name"] else "")
        + f" holds {d['warrant_detail']['value']}, within the {d['warrant_detail']['threshold']} limit."
        if d["warrantable"] else
        f"NOT warrantable: largest owner"
        + (f" ({d['top_owner_name']})" if d["top_owner_name"] else "")
        + f" holds {d['warrant_detail']['value']}, exceeding the {d['warrant_detail']['threshold']} limit."
    )
    price_line = f"${d['latest_price']:,.0f} ({d['latest_yr']})" if d["latest_price"] else "No recent sales"
    change_line = f"{'+' if (d['change_5yr_pct'] or 0) >= 0 else ''}{d['change_5yr_pct']}%" if d["change_5yr_pct"] is not None else "N/A"

    return (
        f"<b>{d['name']}</b>\n"
        f"{d['address']}, {d['county']} County \u00b7 {d['total_units']} units\n\n"
        f"Owner-occupied: <b>{d['owner_occupied_pct']}%</b>\n"
        f"Investor/non-homestead: <b>{d['investor_pct']}%</b>\n"
        f"Out-of-state owners: <b>{d['out_of_state_pct']}%</b>\n"
        f"Latest avg price: <b>{price_line}</b>\n"
        f"5-yr price change: <b>{change_line}</b>\n\n"
        f"{warrant_icon} {warrant_text}"
    )


def _finish_fig(fig, buf):
    plt.tight_layout()
    fig.savefig(buf, format="png", facecolor=BG, dpi=150)
    plt.close(fig)
    buf.seek(0)
    return buf


def generate_condo_chart(detail: dict) -> io.BytesIO:
    """Two-panel figure mirroring the web dashboard's Price & Sales Activity
    and Market Stress Index panels for a single building."""
    data = detail.get("price_trend") or []
    years = [str(r["yr"]) for r in data]
    sales = [int(r["sales"] or 0) for r in data]
    prices = [float(r["avg_price"]) if r["avg_price"] else 0 for r in data]
    stress = [
        round(float(r["nominal_transfers"] or 0) * 100.0 / float(r["sales"] or 1), 1)
        for r in data
    ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.5), facecolor=BG)

    # Panel 1: Price & Sales Activity
    ax1.set_facecolor(BG)
    ax1b = ax1.twinx()
    ax1b.bar(years, sales, color=TEAL, alpha=0.25, width=0.6)
    ax1.plot(years, prices, color=TEAL, linewidth=2.5, marker="o", markersize=5, markerfacecolor=TEAL, zorder=10)
    ax1.set_title("Price & Sales Activity", color=TEXT, fontsize=12, fontweight="bold")
    ax1.tick_params(axis="x", colors=TEXT_DIM, rotation=45)
    ax1.tick_params(axis="y", colors=TEXT_DIM)
    ax1.yaxis.set_major_formatter(lambda v, pos: f"${v/1000:.0f}K" if v < 1e6 else f"${v/1e6:.1f}M")
    ax1.grid(color=GRID, linewidth=0.5, alpha=0.6)
    ax1.set_axisbelow(True)
    ax1b.tick_params(axis="y", colors=TEXT_DIM)
    ax1b.spines["top"].set_visible(False)
    for spine in ax1.spines.values():
        spine.set_color(GRID)

    # Panel 2: Market Stress Index
    ax2.set_facecolor(BG)
    ax2b = ax2.twinx()
    ax2b.bar(years, sales, color=TEXT_DIM, alpha=0.15, width=0.6)
    ax2.plot(years, stress, color="#EF4444", linewidth=2.5, marker="o", markersize=5, markerfacecolor="#EF4444", zorder=10)
    ax2.set_title("Market Stress Index (Nominal Transfer %)", color=TEXT, fontsize=12, fontweight="bold")
    ax2.tick_params(axis="x", colors=TEXT_DIM, rotation=45)
    ax2.tick_params(axis="y", colors=TEXT_DIM)
    ax2.yaxis.set_major_formatter(lambda v, pos: f"{v:.0f}%")
    ax2.grid(color=GRID, linewidth=0.5, alpha=0.6)
    ax2.set_axisbelow(True)
    ax2b.tick_params(axis="y", colors=TEXT_DIM)
    ax2b.spines["top"].set_visible(False)
    for spine in ax2.spines.values():
        spine.set_color(GRID)

    fig.suptitle(f"{detail['name']} \u2014 {detail['address']}", color=TEXT, fontsize=13, fontweight="bold")
    buf = io.BytesIO()
    return _finish_fig(fig, buf)
"""
ADDITIONS TO condo_lookup.py
=============================
Append everything below to the bottom of condo_lookup.py.
Also add this import near the top of condo_lookup.py, alongside the
existing imports:

    from datetime import datetime, date, timedelta

Ported from www/condo_dashboard/api/data.php modes:
  motivated_sellers -> get_motivated_sellers / format_radar_message
  condo_matches     -> get_condo_matches / format_matchmaker_message
  owner_portfolio   -> get_owner_portfolio / format_portfolio_message
  new_owners        -> get_new_owners / format_new_owners_message

All four reuse the same county-branching pattern (St. Lucie vs Martin)
and the same table names/joins as data.php, faithfully preserved
including the %% escaping pymysql requires for literal percent signs
inside LIKE clauses (matches the existing pattern already in
get_condo_building_detail above).
"""


# ---------------------------------------------------------------------------
# Motivated Seller Radar
# ---------------------------------------------------------------------------

def get_motivated_sellers(name: str, county: str):
    """Scored candidates (score >= 40) for a single building."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            if county == "St. Lucie":
                cur.execute("""
                    SELECT ms.ParcelID, sl.UnitNumber as CondoUnit, ms.CurrentOwner,
                        ms.SalePrice, ms.JustValue, ms.PremiumPaid,
                        ms.score, ms.score_reasons, ms.yr_bought, ms.days_held,
                        ms.is_llc_owner, ms.Homestead, ms.MailState
                    FROM martin_motivated_sellers ms
                    JOIN stlucie_parcels p ON p.PropertyID = ms.PropertyID
                    LEFT JOIN stlucie_site_location sl ON sl.PropertyID = ms.PropertyID
                    WHERE p.SubdivisionName = %s AND ms.LUC = '0400' AND ms.county = 'St. Lucie'
                    AND ms.score >= 40
                    ORDER BY ms.score DESC
                    LIMIT 50
                """, (name,))
            else:
                cur.execute("""
                    SELECT ms.ParcelID, p.CondoUnit, ms.CurrentOwner,
                        ms.SalePrice, ms.JustValue, ms.PremiumPaid,
                        ms.score, ms.score_reasons, ms.yr_bought, ms.days_held,
                        ms.is_llc_owner, ms.Homestead, ms.MailState
                    FROM martin_motivated_sellers ms
                    JOIN martin_parcels p ON p.ParcelID = ms.ParcelID
                    WHERE p.SubdivisionDescription = %s AND ms.LUC = '0400' AND ms.county = 'Martin'
                    AND ms.score >= 40
                    ORDER BY ms.score DESC
                    LIMIT 50
                """, (name,))
            return cur.fetchall()
    finally:
        conn.close()


def format_radar_message(name: str, address: str, county: str, sellers: list, limit: int = 10) -> str:
    if not sellers:
        return (
            f"<b>{name}</b>\n{address}, {county} County\n\n"
            f"No motivated-seller candidates scored \u226540 in this building."
        )
    lines = [
        f"\U0001f3f9 <b>Motivated Seller Radar \u2014 {name}</b>",
        f"{address}, {county} County \u00b7 {len(sellers)} scored candidate{'s' if len(sellers) != 1 else ''}\n",
    ]
    for s in sellers[:limit]:
        unit = s.get("CondoUnit") or "\u2014"
        owner = s.get("CurrentOwner") or "Unknown"
        score = s.get("score")
        price = s.get("SalePrice")
        premium = s.get("PremiumPaid")
        hold = s.get("days_held")
        hold_yr = f"{hold / 365.25:.1f}yr" if hold else "\u2014"
        price_str = f"${float(price):,.0f}" if price else "\u2014"
        if premium is not None:
            p = float(premium)
            premium_str = f"{'+' if p >= 0 else ''}{p:.0f}%"
        else:
            premium_str = "\u2014"
        reasons = s.get("score_reasons") or ""
        lines.append(
            f"\u2022 <b>Unit {unit}</b> \u2014 {owner}  [{score}]\n"
            f"  {price_str} \u00b7 {premium_str} premium \u00b7 {hold_yr} hold\n"
            f"  <i>{reasons}</i>"
        )
    if len(sellers) > limit:
        lines.append(f"\n+{len(sellers) - limit} more \u2014 see the web dashboard for the full list.")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Condo Matchmaker
# ---------------------------------------------------------------------------

def _is_recent_buy(last_buy, months: int = 12) -> bool:
    if not last_buy:
        return False
    if isinstance(last_buy, str):
        try:
            last_buy = datetime.strptime(last_buy, "%Y-%m-%d").date()
        except ValueError:
            return False
    elif isinstance(last_buy, datetime):
        last_buy = last_buy.date()
    cutoff = date.today() - timedelta(days=int(months * 30.44))
    return last_buy > cutoff


def get_condo_matches(name: str, county: str):
    """Returns (sellers_with_matched_buyers, total_condo_buyers_tracked).
    Mirrors data.php's inline PHP scoring loop exactly:
      +40 city match, up to +40 price-fit (or +10 if within 25k gap),
      +10/+5 recency, +10 if buyer's own BuyScore >= 70.
      Only buyers scoring >= 30 are kept, top 3 per seller."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            if county == "St. Lucie":
                cur.execute("""
                    SELECT ms.ParcelID, sl.UnitNumber as CondoUnit, ms.CurrentOwner,
                        ms.SalePrice, ms.SiteCity, ms.price_tier,
                        ms.score, ms.score_reasons
                    FROM martin_motivated_sellers ms
                    JOIN stlucie_parcels p ON p.PropertyID = ms.PropertyID
                    LEFT JOIN stlucie_site_location sl ON sl.PropertyID = ms.PropertyID
                    WHERE p.SubdivisionName = %s AND ms.LUC = '0400' AND ms.county = 'St. Lucie'
                    AND ms.score >= 40
                    ORDER BY ms.score DESC
                    LIMIT 50
                """, (name,))
                sellers = cur.fetchall()
                cur.execute("""
                    SELECT BuyerName, IsEntity, PurchasesSince2020, LastBuy,
                        AvgPrice, MinPrice, MaxPrice, PriceTier,
                        PrimaryCity, Cities, BuyScore, MailState
                    FROM martin_motivated_buyers
                    WHERE LandUsePreference = '0400 Residential Condo'
                    AND BuyScore >= 30 AND county = 'St. Lucie'
                    ORDER BY BuyScore DESC
                """)
                all_buyers = cur.fetchall()
            else:
                cur.execute("""
                    SELECT ms.ParcelID, p.CondoUnit, ms.CurrentOwner,
                        ms.SalePrice, ms.SiteCity, ms.price_tier,
                        ms.score, ms.score_reasons
                    FROM martin_motivated_sellers ms
                    JOIN martin_parcels p ON p.ParcelID = ms.ParcelID
                    WHERE p.SubdivisionDescription = %s AND ms.LUC = '0400' AND ms.county = 'Martin'
                    AND ms.score >= 40
                    ORDER BY ms.score DESC
                    LIMIT 50
                """, (name,))
                sellers = cur.fetchall()
                cur.execute("""
                    SELECT BuyerName, IsEntity, PurchasesSince2020, LastBuy,
                        AvgPrice, MinPrice, MaxPrice, PriceTier,
                        PrimaryCity, Cities, BuyScore, MailState
                    FROM martin_motivated_buyers
                    WHERE LandUsePreference = '0400 Residential Condo'
                    AND BuyScore >= 30 AND county = 'Martin'
                    ORDER BY BuyScore DESC
                """)
                all_buyers = cur.fetchall()

            for s in sellers:
                s_city = s.get("SiteCity")
                s_price = float(s.get("SalePrice") or 0)
                scored = []
                for b in all_buyers:
                    match_score = 0
                    cities = b.get("Cities") or ""
                    if b.get("PrimaryCity") == s_city or (s_city and s_city in cities):
                        match_score += 40
                    min_p = float(b.get("MinPrice") or 0)
                    max_p = float(b.get("MaxPrice") or 0)
                    if min_p <= s_price <= max_p:
                        mid = (min_p + max_p) / 2
                        rng = max(max_p - min_p, 1)
                        closeness = 1 - (abs(s_price - mid) / (rng / 2))
                        match_score += 20 + round(20 * max(0, closeness))
                    else:
                        gap = (min_p - s_price) if s_price < min_p else (s_price - max_p)
                        if gap <= 25000:
                            match_score += 10
                    match_score += 10 if _is_recent_buy(b.get("LastBuy")) else 5
                    if float(b.get("BuyScore") or 0) >= 70:
                        match_score += 10
                    if match_score >= 30:
                        scored.append({**b, "match_score": match_score})
                scored.sort(key=lambda x: -x["match_score"])
                s["matched_buyers"] = scored[:3]
            return sellers, len(all_buyers)
    finally:
        conn.close()


def format_matchmaker_message(name: str, address: str, county: str, sellers: list,
                               total_buyers: int, limit: int = 6) -> str:
    matched = [s for s in sellers if s.get("matched_buyers")]
    if not matched:
        return (
            f"<b>{name}</b>\n{address}, {county} County\n\n"
            f"No active buyer matches found for motivated sellers in this building."
        )
    lines = [
        f"\U0001f91d <b>Condo Matchmaker \u2014 {name}</b>",
        f"{len(matched)} seller{'s' if len(matched) != 1 else ''} with active matches "
        f"\u00b7 {total_buyers} buyers tracked county-wide\n",
    ]
    for s in matched[:limit]:
        unit = s.get("CondoUnit") or "\u2014"
        owner = s.get("CurrentOwner") or "Unknown"
        price = s.get("SalePrice")
        price_str = f"${float(price):,.0f}" if price else "\u2014"
        lines.append(f"\U0001f4e4 <b>{owner}</b> \u2014 Unit {unit} \u00b7 {price_str} \u00b7 Score {s.get('score')}")
        for b in s["matched_buyers"]:
            buyer_name = b.get("BuyerName") or "Unknown"
            city = b.get("PrimaryCity") or ""
            min_p, max_p = b.get("MinPrice"), b.get("MaxPrice")
            range_str = f"${float(min_p):,.0f}\u2013${float(max_p):,.0f}" if min_p and max_p else ""
            purchases = b.get("PurchasesSince2020")
            lines.append(
                f"   \u2192 [{b['match_score']}] <b>{buyer_name}</b> \u2014 {city} "
                f"\u00b7 {range_str} \u00b7 {purchases} buys since 2020"
            )
        lines.append("")
    if len(matched) > limit:
        lines.append(f"+{len(matched) - limit} more sellers with matches \u2014 see the web dashboard.")
    return "\n".join(lines).strip()


# ---------------------------------------------------------------------------
# Owner Portfolio
# ---------------------------------------------------------------------------

def get_owner_portfolio(name: str, county: str):
    """Mirrors data.php's owner_portfolio mode. St. Lucie branch does a
    per-group county-wide lookup (N+1 queries) exactly as the PHP does;
    Martin branch uses the pre-built entity_intelligence table."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            if county == "St. Lucie":
                cur.execute("""
                    SELECT o.OwnerFirstName, o.OwnerLastName, o.Street1
                    FROM stlucie_parcels p
                    JOIN stlucie_owners o ON o.PropertyID = p.PropertyID AND o.IsPrimaryFlag = 'True'
                    WHERE p.SubdivisionName = %s AND p.LandUse = '0400'
                """, (name,))
                rows = cur.fetchall()
                total_units = len(rows)
                groups = {}
                for r in rows:
                    first = (r.get("OwnerFirstName") or "").strip()
                    last = (r.get("OwnerLastName") or "").strip()
                    if first.upper() in EXCLUDED_OWNER_NAMES or last.upper() in EXCLUDED_OWNER_NAMES:
                        continue
                    if first == "":
                        if last == "":
                            continue
                        canon = f"ENT::{last.upper()}"
                        display, etype, addr = last, "Entity", ""
                    else:
                        if last == "":
                            continue
                        addr = (r.get("Street1") or "").strip()
                        if addr == "":
                            continue
                        canon = f"IND::{first.upper()}|{last.upper()}|{addr.upper()}"
                        display, etype = f"{first} {last}", "Individual"
                    if canon not in groups:
                        groups[canon] = {
                            "display": display, "type": etype,
                            "addr": addr.upper() if etype == "Individual" else "",
                            "units_in_building": 0,
                        }
                    groups[canon]["units_in_building"] += 1

                owners = []
                for g in groups.values():
                    county_wide = g["units_in_building"]
                    is_bulk = False
                    if g["units_in_building"] >= 2:
                        if g["type"] == "Entity":
                            cur.execute("""
                                SELECT COUNT(*) as cnt FROM stlucie_owners o
                                JOIN stlucie_parcels p ON p.PropertyID = o.PropertyID
                                WHERE o.IsPrimaryFlag = 'True' AND o.OwnerFirstName = ''
                                AND UPPER(o.OwnerLastName) = %s
                            """, (g["display"].upper(),))
                        else:
                            parts = g["display"].split(" ", 1)
                            fn = parts[0]
                            ln = parts[1] if len(parts) > 1 else ""
                            cur.execute("""
                                SELECT COUNT(*) as cnt FROM stlucie_owners o
                                JOIN stlucie_parcels p ON p.PropertyID = o.PropertyID
                                WHERE o.IsPrimaryFlag = 'True'
                                AND UPPER(o.OwnerFirstName) = %s AND UPPER(o.OwnerLastName) = %s
                                AND UPPER(o.Street1) = %s
                            """, (fn.upper(), ln.upper(), g["addr"]))
                        row = cur.fetchone()
                        county_wide = int(row["cnt"]) if row else g["units_in_building"]
                        is_bulk = county_wide >= 2
                    owners.append({
                        "display_name": g["display"], "entity_type": g["type"],
                        "units_in_building": g["units_in_building"],
                        "pct_of_building": round(g["units_in_building"] * 100.0 / total_units, 1) if total_units else 0,
                        "is_bulk_owner": is_bulk, "county_wide_parcels": county_wide,
                        "counties_list": "St. Lucie",
                    })
                owners.sort(key=lambda o: -o["units_in_building"])
                return {"total_units": total_units, "unique_owners": len(owners), "owners": owners}

            # Martin
            cur.execute("""
                SELECT o.OwnerType, o.OwnerFirstName, o.OwnerLastName, m.MailAddress
                FROM martin_parcels p
                JOIN martin_owners o ON o.PropertyID = p.PropertyID AND o.IsPrimaryFlag = '1'
                LEFT JOIN martin_parcel_mailing m ON m.PropertyID = p.PropertyID
                WHERE p.SubdivisionDescription = %s AND p.LandUseCode = '0400'
            """, (name,))
            rows = cur.fetchall()
            total_units = len(rows)
            groups = {}
            for r in rows:
                if r.get("OwnerType") in ("Organization", "Trust"):
                    last = (r.get("OwnerLastName") or "").strip()
                    if last == "":
                        continue
                    canon = last.upper()
                    display, etype = last, r["OwnerType"]
                else:
                    first = (r.get("OwnerFirstName") or "").strip()
                    last = (r.get("OwnerLastName") or "").strip()
                    if first == "" or last == "":
                        continue
                    addr = (r.get("MailAddress") or "").strip()
                    if addr == "":
                        continue
                    canon = f"{first.upper()} {last.upper()} | {addr.upper()}"
                    display, etype = f"{first} {last}", "Individual"
                if canon not in groups:
                    groups[canon] = {"display": display, "type": etype, "units_in_building": 0}
                groups[canon]["units_in_building"] += 1

            owners = []
            for canon, g in groups.items():
                cur.execute("""
                    SELECT county_count, counties_list, mart_parcels, total_txn
                    FROM entity_intelligence WHERE canonical_name = %s
                """, (canon,))
                ent = cur.fetchone()
                owners.append({
                    "display_name": g["display"], "entity_type": g["type"],
                    "units_in_building": g["units_in_building"],
                    "pct_of_building": round(g["units_in_building"] * 100.0 / total_units, 1) if total_units else 0,
                    "is_bulk_owner": bool(ent and int(ent["mart_parcels"] or 0) >= 2),
                    "county_wide_parcels": int(ent["mart_parcels"]) if ent else g["units_in_building"],
                    "counties_list": ent["counties_list"] if ent else "Martin",
                })
            owners.sort(key=lambda o: -o["units_in_building"])
            return {"total_units": total_units, "unique_owners": len(owners), "owners": owners}
    finally:
        conn.close()


def format_portfolio_message(name: str, address: str, county: str, portfolio: dict, limit: int = 12) -> str:
    owners = portfolio["owners"]
    if not owners:
        return f"<b>{name}</b>\n{address}, {county} County\n\nNo owner records found."
    bulk = [o for o in owners if o["is_bulk_owner"]]
    lines = [
        f"\U0001f4c1 <b>Owner Portfolio \u2014 {name}</b>",
        f"{address}, {county} County \u00b7 {portfolio['total_units']} units \u00b7 {portfolio['unique_owners']} unique owners",
    ]
    lines.append(
        f"\u26a0\ufe0f {len(bulk)} bulk owner{'s' if len(bulk) != 1 else ''} (2+ parcels county-wide)\n"
        if bulk else ""
    )
    for o in owners[:limit]:
        bulk_flag = " \U0001f6a9" if o["is_bulk_owner"] else ""
        extra = (
            f" \u00b7 {o['county_wide_parcels']} parcels county-wide"
            if o["county_wide_parcels"] > o["units_in_building"] else ""
        )
        lines.append(
            f"\u2022 <b>{o['display_name']}</b>{bulk_flag} \u2014 "
            f"{o['units_in_building']} unit{'s' if o['units_in_building'] != 1 else ''} "
            f"({o['pct_of_building']}% of building){extra}"
        )
    if len(owners) > limit:
        lines.append(f"\n+{len(owners) - limit} more owners \u2014 see the web dashboard.")
    return "\n".join(l for l in lines if l != "")


# ---------------------------------------------------------------------------
# New Owner Alerts
# ---------------------------------------------------------------------------

def get_new_owners(name: str, county: str, days: int = 90):
    days = max(7, min(365, days))
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            if county == "St. Lucie":
                cur.execute("""
                    SELECT sl.UnitNumber as CondoUnit, t.SaleDate, t.SalePrice,
                        CONCAT(o.OwnerFirstName, ' ', o.OwnerLastName) as new_owner,
                        o.City as MailCity, o.StateProvince as MailState
                    FROM stlucie_transfers t
                    JOIN stlucie_parcels p ON p.PropertyID = t.PropertyID
                    LEFT JOIN stlucie_site_location sl ON sl.PropertyID = t.PropertyID
                    LEFT JOIN stlucie_owners o ON o.PropertyID = t.PropertyID AND o.IsPrimaryFlag = 'True'
                    WHERE p.SubdivisionName = %s AND p.LandUse = '0400'
                    AND t.NALCodeDescription NOT LIKE '%%DO NOT USE%%'
                    AND t.SaleDate >= DATE_SUB(CURDATE(), INTERVAL %s DAY)
                    ORDER BY t.SaleDate DESC
                    LIMIT 50
                """, (name, days))
            else:
                cur.execute("""
                    SELECT p.CondoUnit, t.SaleDate, t.SalePrice, t.Grantee as new_owner,
                        pm.MailCity, pm.MailState
                    FROM martin_transfers t
                    JOIN martin_parcels p ON p.PropertyID = t.PropertyID
                    LEFT JOIN martin_parcel_mailing pm ON pm.PropertyID = t.PropertyID
                    WHERE p.SubdivisionDescription = %s AND p.LandUseCode = '0400'
                    AND t.SalePrice > 100 AND t.SaleDate != '1901-01-01'
                    AND t.SaleDate >= DATE_SUB(CURDATE(), INTERVAL %s DAY)
                    ORDER BY t.SaleDate DESC
                    LIMIT 50
                """, (name, days))
            return cur.fetchall(), days
    finally:
        conn.close()


def format_new_owners_message(name: str, address: str, county: str, rows: list, days: int, limit: int = 15) -> str:
    if not rows:
        return (
            f"<b>{name}</b>\n{address}, {county} County\n\n"
            f"No new owners recorded in the last {days} days."
        )
    lines = [
        f"\U0001f195 <b>New Owner Alerts \u2014 {name}</b>",
        f"{address}, {county} County \u00b7 {len(rows)} new owner{'s' if len(rows) != 1 else ''} in last {days} days\n",
    ]
    for r in rows[:limit]:
        unit = r.get("CondoUnit") or "\u2014"
        owner = (r.get("new_owner") or "").strip() or "Unknown"
        price = r.get("SalePrice")
        price_str = f"${float(price):,.0f}" if price else "\u2014"
        sale_date = r.get("SaleDate")
        date_str = sale_date.strftime("%b %d, %Y") if hasattr(sale_date, "strftime") else str(sale_date)
        city = r.get("MailCity") or ""
        state = r.get("MailState") or ""
        loc = f" \u00b7 {city}, {state}" if city or state else ""
        lines.append(f"\u2022 <b>Unit {unit}</b> \u2014 {owner} \u00b7 {price_str} \u00b7 {date_str}{loc}")
    if len(rows) > limit:
        lines.append(f"\n+{len(rows) - limit} more \u2014 see the web dashboard.")
    return "\n".join(lines)
