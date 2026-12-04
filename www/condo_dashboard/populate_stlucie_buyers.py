"""
St. Lucie County Motivated Buyer Population Script
====================================================
ADAPTED METHODOLOGY — NOT a direct port of populate_martin_buyers.py.

Martin's buyer profiles are built from purchase HISTORY: every transaction a
buyer's name (Grantee) has ever appeared on, whether they still own that
property or not. St. Lucie's stlucie_transfers table has no Grantee column,
so that methodology is not reproducible here.

Instead, this script profiles buyers by CURRENT MULTI-PROPERTY OWNERSHIP:
who currently holds 2+ condo units in St. Lucie County, using each held
property's most recent acquisition date/price as a proxy for "purchase
activity." This is a materially weaker signal than Martin's:

  - It CANNOT see turnover/flipping behavior. A buyer who purchased and
    resold 5 properties in the last two years will not appear at all if
    they currently hold 0-1 units — exactly the kind of active buyer this
    feature is meant to surface.
  - "TotalPurchases"/"PurchasesSince2020" here mean CURRENT HOLDINGS, not
    lifetime purchase count. An owner who bought one property in 2015 and
    has just held it since looks identical, in this count, to a genuinely
    fresh multi-unit acquirer, UNLESS their acquisition dates are recent
    (which the recency scoring does still reward).
  - Do not present this as equivalent fidelity to the Martin buyer data
    anywhere in the UI or in any report generated from it. Label it as
    "current holdings" methodology explicitly.

Scoring weights are otherwise IDENTICAL to Martin's, substituting current
portfolio size for purchase frequency, and most-recent-acquisition-date for
LastBuy, so the two counties' BuyScore numbers are at least broadly
comparable in spirit even though what they measure differs.

Uses the same owner-grouping rules as the concentration check and
populate_stlucie_motivated.py: blank first name = entity (grouped by name
alone); individuals grouped by name + mailing address; known placeholder
names excluded (see docs/DATA_QUALITY_LESSONS.md #12).

SAFETY: uses DELETE ... WHERE county='St. Lucie', NEVER TRUNCATE — the
target table also holds Martin's data.

Run: python3 populate_stlucie_buyers.py [--dry-run]
"""
import os, sys, re
import pymysql
from datetime import date

MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
MYSQL_USER = os.getenv("MYSQL_USER", "crypto")
MYSQL_PASS = os.getenv("MYSQL_PASS", "")
MYSQL_DB   = os.getenv("MYSQL_DB",   "rt_realestate")

DRY_RUN = '--dry-run' in sys.argv

EXCLUDED_OWNER_NAMES = ['RESIDENT', 'OCCUPANT', 'UNKNOWN', 'VACANT',
                         'PROPERTY OWNER', 'CURRENT OWNER', 'HOMEOWNER']


def get_conn():
    return pymysql.connect(host=MYSQL_HOST, port=MYSQL_PORT,
                            user=MYSQL_USER, password=MYSQL_PASS,
                            database=MYSQL_DB, charset='utf8mb4',
                            autocommit=False)


def is_entity(name):
    n = (name or '').upper()
    return bool(re.search(r'\b(LLC|L\.L\.C|INC|CORP|TRUST|RLTY|REALTY|PROP|PROPERTIES|'
                           r'INVEST|GROUP|PARTNER|FUND|ACQUISIT|CAPITAL|ASSET|HOLDING|'
                           r'DEVELOPMENT|DEV|MGMT|MANAGEMENT|VENTURES?)\b', n))


def price_tier(price):
    p = float(price or 0)
    if p >= 800000: return 'Ultra-Premium'
    if p >= 500000: return 'Luxury'
    if p >= 300000: return 'Mid-Market'
    return 'Entry'


def score_buyer(purchases, last_buy_date, avg_price, min_price, max_price,
                is_entity_flag, cities_count, mail_state):
    score = 0
    reasons = []
    today = date.today()
    if purchases >= 10:
        score += 40; reasons.append(f'{purchases} current holdings — highly active portfolio')
    elif purchases >= 5:
        score += 30; reasons.append(f'{purchases} current holdings — active portfolio')
    elif purchases >= 3:
        score += 20; reasons.append(f'{purchases} current holdings — repeat owner')
    else:
        score += 10; reasons.append(f'{purchases} current holdings')
    if last_buy_date:
        days_ago = (today - last_buy_date).days
        if days_ago <= 180:
            score += 25; reasons.append('Acquired a unit in last 6 months')
        elif days_ago <= 365:
            score += 20; reasons.append('Acquired a unit in last 12 months')
        elif days_ago <= 730:
            score += 10; reasons.append('Acquired a unit in last 24 months')
    if is_entity_flag:
        score += 15; reasons.append('Entity buyer (LLC/Corp/Trust)')
    if avg_price > 0 and max_price > 0 and min_price > 0:
        spread = (max_price - min_price) / avg_price
        if spread < 0.3:
            score += 10; reasons.append('Consistent price range — focused strategy')
    if cities_count >= 3:
        score += 5; reasons.append(f'Active in {cities_count} cities')
    if mail_state and mail_state.strip().upper() not in ('FL', ''):
        score += 10; reasons.append(f'Out-of-state buyer ({mail_state.strip()})')
    return min(score, 100), ' · '.join(reasons)


def main():
    conn = get_conn()
    print(f"{'DRY RUN — ' if DRY_RUN else ''}Building St. Lucie current-holdings buyer profiles...")

    with conn.cursor(pymysql.cursors.DictCursor) as cur:
        cur.execute("""
            SELECT * FROM (
                SELECT
                    p.PropertyID,
                    o.OwnerFirstName,
                    o.OwnerLastName,
                    o.Street1 AS MailStreet,
                    o.City AS MailCity,
                    o.StateProvince AS MailState,
                    sl.Jurisdiction AS SiteCity,
                    p.SiteAddress,
                    t.SaleDate,
                    t.SalePrice,
                    ROW_NUMBER() OVER (
                        PARTITION BY t.PropertyID
                        ORDER BY t.SaleDate DESC, t.SalePrice DESC, t.id DESC
                    ) AS rn
                FROM stlucie_parcels p
                JOIN stlucie_owners o ON o.PropertyID = p.PropertyID AND o.IsPrimaryFlag = 'True'
                LEFT JOIN stlucie_site_location sl ON sl.PropertyID = p.PropertyID
                LEFT JOIN stlucie_transfers t
                    ON t.PropertyID = p.PropertyID
                    AND t.DeedDescription = 'Warranty Deed'
                    AND t.NALCodeDescription NOT LIKE '%DO NOT USE%'
                    AND t.SalePrice > 50000
                WHERE p.LandUse = '0400'
            ) ranked
            WHERE rn = 1
        """)
        rows = cur.fetchall()
        print(f"Found {len(rows):,} condo units with identifiable current owner")

        groups = {}
        for r in rows:
            first = (r.get('OwnerFirstName') or '').strip()
            last = (r.get('OwnerLastName') or '').strip()
            if not last or last.upper() in EXCLUDED_OWNER_NAMES:
                continue
            if not first:
                key = last.upper()
                display = last
                entity = True
            else:
                addr = (r.get('MailStreet') or '').strip().upper()
                key = f"{first.upper()} {last.upper()}|{addr}"
                display = f"{first} {last}"
                entity = is_entity(display)
            g = groups.setdefault(key, {
                'display': display, 'entity': entity, 'properties': [],
                'mail_state': r.get('MailState'), 'mail_city': r.get('MailCity'),
            })
            g['properties'].append(r)

        multi = {k: g for k, g in groups.items() if len(g['properties']) >= 2}
        print(f"Found {len(multi):,} owners currently holding 2+ condo units")

        results = []
        for key, g in multi.items():
            props = g['properties']
            prices = [float(p['SalePrice']) for p in props if p.get('SalePrice')]
            dates = [(p['SaleDate'].date() if hasattr(p['SaleDate'], 'date') and callable(p['SaleDate'].date) else p['SaleDate']) for p in props if p.get('SaleDate')]
            cities = sorted(set(p['SiteCity'] for p in props if p.get('SiteCity')))
            if not prices or not dates:
                continue
            avg_price = sum(prices) / len(prices)
            min_price = min(prices)
            max_price = max(prices)
            first_buy = min(dates)
            last_buy = max(dates)
            city_counts = {}
            for p in props:
                c = p.get('SiteCity')
                if c: city_counts[c] = city_counts.get(c, 0) + 1
            primary_city = max(city_counts, key=city_counts.get) if city_counts else None
            recent_props = sorted(props, key=lambda p: p['SaleDate'] or date.min, reverse=True)[:3]
            recent_str = ' | '.join(
                f"{p.get('SiteAddress', '')} {p.get('SiteCity', '')}".strip() for p in recent_props
            )

            score, reasons = score_buyer(
                purchases=len(props),
                last_buy_date=last_buy,
                avg_price=avg_price,
                min_price=min_price,
                max_price=max_price,
                is_entity_flag=g['entity'],
                cities_count=len(cities),
                mail_state=g['mail_state'] or '',
            )
            results.append({
                'BuyerName': g['display'][:300],
                'IsEntity': 1 if g['entity'] else 0,
                'TotalPurchases': len(props),
                'PurchasesSince2020': len(props),
                'FirstBuy': first_buy,
                'LastBuy': last_buy,
                'AvgPrice': round(avg_price, 0),
                'MinPrice': round(min_price, 0),
                'MaxPrice': round(max_price, 0),
                'PriceTier': price_tier(avg_price),
                'PrimaryCity': (primary_city or '')[:60],
                'Cities': ', '.join(cities)[:500],
                'CitiesCount': len(cities),
                'MailState': (g['mail_state'] or '')[:10],
                'MailCity': (g['mail_city'] or '')[:60],
                'BuyScore': score,
                'ScoreReasons': reasons[:500],
                'LandUsePreference': '0400 Residential Condo',
                'RecentProperties': recent_str[:1000] if recent_str else None,
            })

        if DRY_RUN:
            print("\n--- Sample of first 10 scored buyer profiles (dry run, no writes) ---")
            for r in sorted(results, key=lambda x: -x['BuyScore'])[:10]:
                print(f"  {r['BuyerName']:<35} score={r['BuyScore']:<4} "
                      f"holdings={r['TotalPurchases']:<3} avg=${r['AvgPrice']:>10,.0f}  {r['ScoreReasons']}")
            print(f"\nDry run complete. {len(results)} total buyer profiles found. Re-run without --dry-run to write.")
            conn.close()
            return

        cur.execute("DELETE FROM martin_motivated_buyers WHERE county = 'St. Lucie'")
        conn.commit()
        print("Cleared existing St. Lucie buyer records (Martin's data untouched)")

        insert_sql = """
            INSERT INTO martin_motivated_buyers
            (BuyerName, IsEntity, TotalPurchases, PurchasesSince2020,
             FirstBuy, LastBuy, AvgPrice, MinPrice, MaxPrice, PriceTier,
             PrimaryCity, Cities, CitiesCount, MailState, MailCity,
             BuyScore, ScoreReasons, LandUsePreference, RecentProperties, county)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'St. Lucie')
        """
        batch = []
        hot = warm = 0
        for r in results:
            if r['BuyScore'] >= 70: hot += 1
            elif r['BuyScore'] >= 50: warm += 1
            batch.append((
                r['BuyerName'], r['IsEntity'], r['TotalPurchases'], r['PurchasesSince2020'],
                r['FirstBuy'], r['LastBuy'], r['AvgPrice'], r['MinPrice'], r['MaxPrice'], r['PriceTier'],
                r['PrimaryCity'], r['Cities'], r['CitiesCount'], r['MailState'], r['MailCity'],
                r['BuyScore'], r['ScoreReasons'], r['LandUsePreference'], r['RecentProperties'],
            ))
            if len(batch) >= 200:
                cur.executemany(insert_sql, batch)
                conn.commit()
                print(f"  Inserted {len(batch)} buyer profiles...")
                batch = []
        if batch:
            cur.executemany(insert_sql, batch)
            conn.commit()

    print(f"\n{'='*55}")
    print(f"  ST. LUCIE BUYER POPULATION COMPLETE")
    print(f"{'='*55}")
    print(f"  Total buyer profiles: {len(results):,}")
    print(f"  HOT buyers (70+): {hot:,}")
    print(f"  WARM buyers (50-69): {warm:,}")
    conn.close()


if __name__ == '__main__':
    main()
