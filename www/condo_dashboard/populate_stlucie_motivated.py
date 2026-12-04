"""
St. Lucie County Motivated Seller Population Script
====================================================
Mirrors populate_martin_motivated.py's methodology, adapted for St. Lucie's
schema. Identifies peak buyers (2021-2022) still holding in 2025/2026,
scores them by motivation level, and inserts into the SHARED
martin_motivated_sellers table with county='St. Lucie'.

Key adaptations from the Martin version (see docs/DATA_QUALITY_LESSONS.md #12
and the St. Lucie import notes for why these differ):
  - No Grantee column exists in stlucie_transfers. Since a property that
    hasn't resold since its peak purchase still has that same buyer as its
    CURRENT owner, we join to stlucie_owners for owner identity instead of
    reading it off the transfer record.
  - Deed type filtered on DeedDescription = 'Warranty Deed' (covers both the
    'WD' and 'DEED-WD' codes) rather than a single code string.
  - All transfer queries exclude NALCodeDescription LIKE '%DO NOT USE%'
    (St. Lucie's explicit disqualified-sale flag).
  - Homestead status uses St. Lucie's 8 homestead exemption codes, not
    Martin's single '01' code.
  - No structure/bedroom table was imported for St. Lucie; Bedrooms is left
    NULL (it's display-only, not part of the scoring formula).

Scoring factors (max 100) — IDENTICAL to Martin, for cross-county consistency:
  - Non-homestead (investor)            +25
  - LLC owner                           +15
  - Premium paid over just value        +10 (>20%), +20 (>50%), +25 (>100%)
  - Hold period (longer = more motivated) +5 (2yr), +10 (3yr+)
  - Price tier (high value = more motivated) +5 luxury, +10 ultra
  - Out-of-state mailing address         +10
  - Multiple properties same owner       +5

SAFETY: uses DELETE ... WHERE county='St. Lucie', NEVER TRUNCATE — the
target table also holds Martin's data and must not be wiped.

Run: python3 populate_stlucie_motivated.py [--dry-run]
"""
import os, sys, pymysql, re
from datetime import date

MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
MYSQL_USER = os.getenv("MYSQL_USER", "crypto")
MYSQL_PASS = os.getenv("MYSQL_PASS", "")
MYSQL_DB   = os.getenv("MYSQL_DB",   "rt_realestate")

DRY_RUN = '--dry-run' in sys.argv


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


def score_record(r):
    score   = 0
    reasons = []
    hs        = r.get('Homestead', 'N')
    is_llc    = r.get('is_llc_owner', 0)
    premium   = float(r.get('PremiumPaid') or 0)
    days_held = int(r.get('days_held') or 0)
    price     = float(r.get('SalePrice') or 0)
    mail_state = (r.get('MailState') or '').strip().upper()

    if hs != 'Y':
        score += 25
        reasons.append('Non-homestead investor')
    if is_llc:
        score += 15
        reasons.append('LLC ownership')
    if premium >= 100:
        score += 25
        reasons.append(f'+{premium:.0f}% over assessed at purchase')
    elif premium >= 50:
        score += 20
        reasons.append(f'+{premium:.0f}% over assessed at purchase')
    elif premium >= 20:
        score += 10
        reasons.append(f'+{premium:.0f}% over assessed at purchase')
    yrs = days_held / 365.25
    if yrs >= 3:
        score += 10
        reasons.append(f'{yrs:.1f}yr hold — extended carrying costs')
    elif yrs >= 2:
        score += 5
        reasons.append(f'{yrs:.1f}yr hold')
    if mail_state and mail_state != 'FL':
        score += 10
        reasons.append(f'Out-of-state owner ({mail_state})')
    if price >= 800000:
        score += 10
        reasons.append('Ultra-premium purchase')
    elif price >= 500000:
        score += 5
        reasons.append('Luxury purchase')
    return min(score, 100), ' · '.join(reasons)


def main():
    conn = get_conn()
    print(f"{'DRY RUN — ' if DRY_RUN else ''}Fetching St. Lucie peak buyers (2021-2022) still holding...")

    with conn.cursor(pymysql.cursors.DictCursor) as cur:
        cur.execute("""
            SELECT * FROM (
                SELECT
                    t.PropertyID,
                    p.ParcelID,
                    t.SaleDate,
                    t.SalePrice,
                    t.Deed                                          AS DeedType,
                    t.Grantor                                       AS PeakSeller,
                    p.SiteAddress,
                    sl.Jurisdiction                                 AS SiteCity,
                    sl.LocationPostal                               AS SiteZip,
                    o.OwnerFirstName,
                    o.OwnerLastName,
                    o.Street1                                       AS MailStreet,
                    o.City                                          AS MailCity,
                    o.StateProvince                                 AS MailState,
                    o.PostalCodeFull                                AS MailZip,
                    CASE WHEN ex.PropertyID IS NOT NULL THEN 'Y' ELSE 'N' END AS Homestead,
                    a.TotalAppraisedValue                           AS JustValue,
                    a.TotalAssessedValue                            AS AssessedValue,
                    p.LandUse                                       AS LUC,
                    DATEDIFF(CURDATE(), t.SaleDate)                 AS days_held,
                    YEAR(t.SaleDate)                                AS yr_bought,
                    ROW_NUMBER() OVER (
                        PARTITION BY t.PropertyID
                        ORDER BY t.SaleDate DESC, t.SalePrice DESC, t.id DESC
                    ) AS rn
                FROM stlucie_transfers t
                JOIN stlucie_parcels p ON p.PropertyID = t.PropertyID
                LEFT JOIN stlucie_site_location sl ON sl.PropertyID = t.PropertyID
                LEFT JOIN stlucie_owners o ON o.PropertyID = t.PropertyID AND o.IsPrimaryFlag = 'True'
                LEFT JOIN stlucie_assessments a ON a.PropertyID = t.PropertyID
                LEFT JOIN stlucie_exemptions ex
                    ON ex.PropertyID = t.PropertyID
                    AND ex.Exemption IN ('0500','0509','0550','0565','0600','0700','0750','0800')
                WHERE t.DeedDescription = 'Warranty Deed'
                  AND t.NALCodeDescription NOT LIKE '%DO NOT USE%'
                  AND p.LandUse = '0400'
            ) ranked
            WHERE rn = 1
              AND yr_bought IN (2021, 2022)
              AND SalePrice >= 150000
              AND SalePrice < 30000000
            ORDER BY SalePrice DESC
        """)
        rows = cur.fetchall()
        print(f"Found {len(rows):,} peak buyers still holding")

        # Build CurrentOwner display name from first/last (blank first = entity, per lesson #12)
        for r in rows:
            first = (r.get('OwnerFirstName') or '').strip()
            last = (r.get('OwnerLastName') or '').strip()
            r['CurrentOwner'] = (f"{first} {last}".strip() if first else last)
            r['is_llc_owner'] = 1 if is_entity(r['CurrentOwner']) else 0

        # Multi-property bonus
        owner_counts = {}
        for r in rows:
            owner = (r['CurrentOwner'] or '').strip().upper()
            owner_counts[owner] = owner_counts.get(owner, 0) + 1

        if DRY_RUN:
            print("\n--- Sample of first 10 scored records (dry run, no writes) ---")
            for r in rows[:10]:
                jv = float(r['JustValue'] or 0)
                sale_price = float(r['SalePrice'] or 0)
                premium = round((sale_price - jv) / jv * 100, 1) if jv > 0 else 0.0
                r['PremiumPaid'] = premium
                score, reasons = score_record(r)
                if owner_counts.get(r['CurrentOwner'].strip().upper(), 0) > 1:
                    score = min(score + 5, 100)
                    reasons += ' · Multi-property owner'
                print(f"  {r['CurrentOwner']:<35} score={score:<4} price=${sale_price:>10,.0f}  {reasons}")
            print(f"\nDry run complete. {len(rows)} total candidates found. Re-run without --dry-run to write.")
            conn.close()
            return

        # SAFE: scoped delete, never TRUNCATE (this table also holds Martin's data)
        cur.execute("DELETE FROM martin_motivated_sellers WHERE county = 'St. Lucie'")
        conn.commit()
        print("Cleared existing St. Lucie records (Martin's data untouched)")

        insert_sql = """
            INSERT INTO martin_motivated_sellers
            (PropertyID, ParcelID, SaleDate, SalePrice, DeedType,
             CurrentOwner, PeakSeller, SiteAddress, SiteCity, SiteZip,
             MailStreet, MailCity, MailState, MailZip,
             Homestead, JustValue, AssessedValue, PremiumPaid,
             Bedrooms, LUC, score, score_reasons,
             yr_bought, days_held, is_llc_owner, price_tier, county)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'St. Lucie')
        """
        batch = []
        hot = warm = mod = 0
        for r in rows:
            sale_price = float(r['SalePrice'] or 0)
            jv = float(r['JustValue'] or 0)
            premium = round((sale_price - jv) / jv * 100, 1) if jv > 0 else 0.0
            r['PremiumPaid'] = premium
            owner = (r['CurrentOwner'] or '').strip().upper()
            score, reasons = score_record(r)
            if owner_counts.get(owner, 0) > 1:
                score = min(score + 5, 100)
                reasons += ' · Multi-property owner'
            tier = price_tier(sale_price)
            if score >= 80: hot += 1
            elif score >= 60: warm += 1
            elif score >= 40: mod += 1
            batch.append((
                r['PropertyID'], r['ParcelID'],
                r['SaleDate'], sale_price, r['DeedType'],
                (r['CurrentOwner'] or '')[:300],
                (r['PeakSeller'] or '')[:300],
                (r['SiteAddress'] or '')[:200],
                (r['SiteCity'] or '')[:60],
                (r['SiteZip'] or '')[:15],
                (r['MailStreet'] or '')[:150],
                (r['MailCity'] or '')[:60],
                (r['MailState'] or '')[:10],
                (r['MailZip'] or '')[:15],
                r['Homestead'],
                jv if jv > 0 else None,
                float(r['AssessedValue'] or 0) or None,
                premium,
                None,  # Bedrooms — not available for St. Lucie
                (r['LUC'] or '')[:10],
                score, reasons[:500],
                r['yr_bought'], r['days_held'],
                r['is_llc_owner'], tier,
            ))
            if len(batch) >= 500:
                cur.executemany(insert_sql, batch)
                conn.commit()
                print(f"  Inserted {len(batch)} records...")
                batch = []
        if batch:
            cur.executemany(insert_sql, batch)
            conn.commit()

    print(f"\n{'='*50}")
    print(f"  ST. LUCIE POPULATION COMPLETE")
    print(f"{'='*50}")
    print(f"  Total candidates: {len(rows):,}")
    print(f"  HOT  (80+): {hot:,}")
    print(f"  WARM (60-79): {warm:,}")
    print(f"  MOD  (40-59): {mod:,}")
    conn.close()


if __name__ == '__main__':
    main()
