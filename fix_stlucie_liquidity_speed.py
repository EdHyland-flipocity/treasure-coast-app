path = "www/stlucie_report/api/data.php"

with open(path, "r") as f:
    content = f.read()

old = """    $liquidity = $pdo->query("
        SELECT YEAR(t1.SaleDate) AS yr,
            ROUND(AVG(DATEDIFF(t2.SaleDate,t1.SaleDate))) AS avg_hold_days,
            ROUND(AVG(DATEDIFF(t2.SaleDate,t1.SaleDate))/365.25,2) AS avg_hold_years,
            COUNT(*) AS resale_pairs
        FROM stlucie_transfers_clean t1
        JOIN stlucie_transfers_clean t2
            ON t1.PropertyID=t2.PropertyID AND t2.SaleDate>t1.SaleDate
            AND t2.SalePrice>10000 AND t2.DeedDescription='Warranty Deed'
        WHERE t1.SalePrice>10000 AND t1.DeedDescription='Warranty Deed'
          AND YEAR(t1.SaleDate) BETWEEN 2009 AND 2025
          AND NOT EXISTS(SELECT 1 FROM stlucie_transfers_clean t3
              WHERE t3.PropertyID=t1.PropertyID
                AND t3.SaleDate>t1.SaleDate AND t3.SaleDate<t2.SaleDate
                AND t3.DeedDescription='Warranty Deed')
        GROUP BY YEAR(t1.SaleDate) ORDER BY yr
    ")->fetchAll();"""

new = """    // Pre-computed in stlucie_resale_pairs -- the live self-join version of
    // this query took 12.8s alone (see DATA_QUALITY_LESSONS.md); this project's
    // own established pattern (martin_flip_pairs) is to never run self-joins
    // on large transfer tables live, always precompute.
    $liquidity = $pdo->query("
        SELECT YEAR(buy_date) AS yr,
            ROUND(AVG(hold_days)) AS avg_hold_days,
            ROUND(AVG(hold_days)/365.25,2) AS avg_hold_years,
            COUNT(*) AS resale_pairs
        FROM stlucie_resale_pairs
        WHERE YEAR(buy_date) BETWEEN 2009 AND 2025
        GROUP BY YEAR(buy_date) ORDER BY yr
    ")->fetchAll();"""

count = content.count(old)
if count != 1:
    print(f"ABORTED - expected 1 match, found {count}. No changes written.")
else:
    import shutil, datetime
    shutil.copy(path, f"{path}.bak-{datetime.date.today().isoformat()}-preliquidityfix")
    content = content.replace(old, new)
    with open(path, "w") as f:
        f.write(content)
    print("Liquidity section swapped to use stlucie_resale_pairs.")
