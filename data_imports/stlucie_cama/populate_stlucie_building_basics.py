#!/usr/bin/env python3
"""
Imports BuildingBasics.csv into stlucie_building_basics.
This table is St. Lucie-only (unlike martin_motivated_buyers/sellers which are
shared across counties) so a full TRUNCATE + reload is safe here, no county
filter needed on the DELETE.
"""
import csv
import pymysql
import sys

CSV_PATH = "BuildingBasics.csv"  # run this script from inside data_imports/stlucie_cama/

DB_CONFIG = dict(
    host="127.0.0.1",
    port=3306,
    user="crypto",
    password="#42RevresBew!",
    database="rt_realestate",
    charset="utf8mb4",
)

def clean_int(val, min_val=None, max_val=None):
    val = (val or "").strip()
    if val == "":
        return None
    try:
        n = int(float(val))
    except ValueError:
        return None
    if min_val is not None and n < min_val:
        return None
    if max_val is not None and n > max_val:
        return None
    return n

def clean_decimal(val):
    val = (val or "").strip()
    if val == "":
        return None
    try:
        return float(val)
    except ValueError:
        return None

def clean_str(val, max_len=None):
    val = (val or "").strip()
    if val == "":
        return None
    if max_len:
        val = val[:max_len]
    return val

def main():
    conn = pymysql.connect(**DB_CONFIG)
    cur = conn.cursor()

    print("Truncating stlucie_building_basics (St. Lucie-only table, safe to reload fully)...")
    cur.execute("TRUNCATE TABLE stlucie_building_basics")
    conn.commit()

    insert_sql = """
        INSERT INTO stlucie_building_basics
            (PropertyID, ParcelID, BuildingID, BuildingSequence, GrossArea, FinishedArea,
             YearBuilt, EffectiveYearBuilt, BuildingType, BuildingTypeDescription,
             CondoLocation, CondoPercentOwner)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """

    batch = []
    batch_size = 2000
    total_read = 0
    total_inserted = 0
    skipped_no_propertyid = 0

    with open(CSV_PATH, newline="", encoding="utf-8", errors="replace") as f:
        reader = csv.DictReader(f)
        for row in reader:
            total_read += 1
            pid = clean_int(row.get("PropertyID"))
            if pid is None:
                skipped_no_propertyid += 1
                continue

            batch.append((
                pid,
                clean_str(row.get("ParcelID"), 30),
                clean_str(row.get("BuildingID"), 20),
                clean_int(row.get("BuildingSequence"), 0, 127),
                clean_decimal(row.get("GrossArea")),
                clean_decimal(row.get("FinishedArea")),
                clean_int(row.get("YearBuilt"), 1800, 2026),
                clean_int(row.get("EffectiveYearBuilt"), 1800, 2026),
                clean_str(row.get("BuildingType"), 10),
                clean_str(row.get("BuildingTypeDescription"), 100),
                clean_str(row.get("CondoLocation"), 30),
                clean_decimal(row.get("CondoPercentOwner")),
            ))

            if len(batch) >= batch_size:
                cur.executemany(insert_sql, batch)
                conn.commit()
                total_inserted += len(batch)
                print(f"  ...{total_inserted} rows inserted", end="\r")
                batch = []

    if batch:
        cur.executemany(insert_sql, batch)
        conn.commit()
        total_inserted += len(batch)

    print(f"\nDone. Read {total_read} rows, inserted {total_inserted}, skipped {skipped_no_propertyid} (missing PropertyID).")

    cur.execute("SELECT COUNT(*) FROM stlucie_building_basics")
    print(f"Final row count in table: {cur.fetchone()[0]}")

    cur.execute("SELECT COUNT(DISTINCT PropertyID) FROM stlucie_building_basics")
    print(f"Unique PropertyIDs: {cur.fetchone()[0]}")

    cur.execute("""
        SELECT COUNT(*) FROM stlucie_building_basics
        WHERE YearBuilt IS NOT NULL AND YearBuilt > 1900
    """)
    print(f"Rows with usable YearBuilt: {cur.fetchone()[0]}")

    cur.close()
    conn.close()

if __name__ == "__main__":
    main()
