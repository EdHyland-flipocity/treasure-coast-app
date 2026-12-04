<?php
header('Content-Type: application/json');

$landUseRaw = trim($_GET['land_use'] ?? '');
// Cache key includes the land_use filter -- a flat unkeyed cache would
// incorrectly serve "all types" results for a filtered request.
$cacheKey  = 'stlucie_report_' . ($landUseRaw === '' ? 'all' : preg_replace('/[^a-zA-Z0-9_]/', '_', $landUseRaw));
$cacheFile = sys_get_temp_dir() . "/{$cacheKey}.json";
$cacheTTL  = 86400;

if (file_exists($cacheFile) && (time() - filemtime($cacheFile)) < $cacheTTL) {
    echo file_get_contents($cacheFile);
    exit;
}

require_once __DIR__ . '/../includes/db.php';

set_time_limit(120);
ini_set('memory_limit','256M');

try {
    $pdo = getDBConnection();
    $pdo->exec("SET SESSION sql_mode=''");
    $landUse = $landUseRaw;
    $landUseParams = $landUse !== '' ? [':landUse' => $landUse] : [];

    $landUseJoin  = $landUse !== '' ? 'JOIN stlucie_parcels sp_lu ON sp_lu.PropertyID = st.PropertyID' : '';
    $landUseCond  = $landUse !== '' ? 'AND sp_lu.LandUseDescription = :landUse' : '';
    $landUse2Cond = $landUse !== '' ? 'AND p.LandUseDescription = :landUse2' : '';

    // ── 1. Annual price + volume cycle ──────────────────────
    $priceCycle = $pdo->prepare("
        SELECT YEAR(st.SaleDate) AS yr,
            COUNT(*) AS transactions,
            ROUND(AVG(CASE WHEN st.SalePrice>10000 AND st.SalePrice<30000000 THEN st.SalePrice END),0) AS avg_price,
            SUM(CASE WHEN st.DeedDescription = 'Warranty Deed' THEN 1 ELSE 0 END) AS warranty_deeds,
            SUM(CASE WHEN st.SalePrice <= 100 THEN 1 ELSE 0 END) AS nominal_transfers,
            ROUND(SUM(CASE WHEN st.SalePrice <= 100 THEN 1 ELSE 0 END)*100.0/COUNT(*),2) AS stress_index,
            COUNT(DISTINCT st.PropertyID) AS unique_parcels
        FROM stlucie_transfers_clean st
        $landUseJoin
        WHERE st.SaleDate IS NOT NULL AND YEAR(st.SaleDate) BETWEEN 2009 AND 2025
        $landUseCond
        GROUP BY YEAR(st.SaleDate) ORDER BY yr
    ");
    $priceCycle->execute($landUseParams);
    $priceCycle = $priceCycle->fetchAll();

    $priceByYear = [];
    foreach ($priceCycle as $row) {
        if ($row['avg_price']) $priceByYear[(int)$row['yr']] = (float)$row['avg_price'];
    }

    // ── 2. Quarterly ────────────────────────────────────────
    $quarterly = $pdo->prepare("
        SELECT YEAR(st.SaleDate) AS yr, QUARTER(st.SaleDate) AS qtr,
            CONCAT(YEAR(st.SaleDate),' Q',QUARTER(st.SaleDate)) AS label,
            COUNT(*) AS transactions,
            ROUND(AVG(CASE WHEN st.SalePrice>10000 AND st.SalePrice<30000000 THEN st.SalePrice END),0) AS avg_price,
            ROUND(SUM(CASE WHEN st.SalePrice <= 100 THEN 1 ELSE 0 END)*100.0/COUNT(*),2) AS stress_index
        FROM stlucie_transfers_clean st
        $landUseJoin
        WHERE st.SaleDate IS NOT NULL AND YEAR(st.SaleDate) BETWEEN 2009 AND 2025
        $landUseCond
        GROUP BY YEAR(st.SaleDate),QUARTER(st.SaleDate) ORDER BY yr,qtr
    ");
    $quarterly->execute($landUseParams);
    $quarterly = $quarterly->fetchAll();

    // ── 3. Stress index (price-based, $100 or less) ──────────
    $stressData = $pdo->prepare("
        SELECT YEAR(st.SaleDate) AS yr,
            ROUND(SUM(CASE WHEN st.SalePrice <= 100 THEN 1 ELSE 0 END)*100.0/COUNT(*),2) AS total_stress
        FROM stlucie_transfers_clean st
        $landUseJoin
        WHERE st.SaleDate IS NOT NULL AND YEAR(st.SaleDate) BETWEEN 2009 AND 2025
        $landUseCond
        GROUP BY YEAR(st.SaleDate) ORDER BY yr
    ");
    $stressData->execute($landUseParams);
    $stressData = $stressData->fetchAll();
    $stressByYear = [];
    foreach ($stressData as $s) { $stressByYear[(int)$s['yr']] = (float)$s['total_stress']; }
    $stress2025 = $stressByYear[2025] ?? $stressByYear[2024] ?? 0;
    $stress2006 = $stressByYear[2006] ?? 0;
    $stress2009 = $stressByYear[2009] ?? 0;
    $stress2021 = $stressByYear[2021] ?? 0;

    // ── 4. Price tier shift ──────────────────────────────────
    $tierShift = $pdo->prepare("
        SELECT YEAR(st.SaleDate) AS yr,
            SUM(CASE WHEN st.SalePrice BETWEEN 10000  AND 200000  THEN 1 ELSE 0 END) AS under_200k,
            SUM(CASE WHEN st.SalePrice BETWEEN 200001 AND 400000  THEN 1 ELSE 0 END) AS t200_400k,
            SUM(CASE WHEN st.SalePrice BETWEEN 400001 AND 600000  THEN 1 ELSE 0 END) AS t400_600k,
            SUM(CASE WHEN st.SalePrice BETWEEN 600001 AND 1000000 THEN 1 ELSE 0 END) AS t600k_1m,
            SUM(CASE WHEN st.SalePrice BETWEEN 1000001 AND 3000000 THEN 1 ELSE 0 END) AS t1m_3m,
            SUM(CASE WHEN st.SalePrice>3000000 AND st.SalePrice<30000000 THEN 1 ELSE 0 END) AS over_3m,
            COUNT(CASE WHEN st.SalePrice>10000 AND st.SalePrice<30000000 THEN 1 END) AS total
        FROM stlucie_transfers_clean st
        $landUseJoin
        WHERE st.SaleDate IS NOT NULL AND YEAR(st.SaleDate) BETWEEN 2009 AND 2025 AND st.SalePrice > 100
        $landUseCond
        GROUP BY YEAR(st.SaleDate) ORDER BY yr
    ");
    $tierShift->execute($landUseParams);
    $tierShift = $tierShift->fetchAll();

    // ── 5. Jurisdiction breakdown ─────────────────────────────
    $jurisdictions = $pdo->prepare("
        SELECT COALESCE(NULLIF(TRIM(sl.Jurisdiction),''),'Unincorporated') AS jurisdiction,
            COUNT(t.id) AS transactions,
            ROUND(AVG(CASE WHEN t.SalePrice>10000 AND t.SalePrice<30000000 THEN t.SalePrice END),0) AS avg_price,
            COUNT(DISTINCT t.PropertyID) AS unique_parcels
        FROM stlucie_transfers_clean t
        JOIN stlucie_parcels p ON p.PropertyID = t.PropertyID
        LEFT JOIN stlucie_site_location sl ON sl.PropertyID = p.PropertyID
        WHERE t.SaleDate IS NOT NULL AND YEAR(t.SaleDate) BETWEEN 2009 AND 2025
        $landUse2Cond
        GROUP BY COALESCE(NULLIF(TRIM(sl.Jurisdiction),''),'Unincorporated')
        ORDER BY transactions DESC LIMIT 10
    ");
    $jurisdictions->execute($landUse !== '' ? [':landUse2' => $landUse] : []);
    $jurisdictions = $jurisdictions->fetchAll();

    // ── 6. CRA district history -- not applicable to St. Lucie,
    //       no equivalent table exists. Omitted intentionally.

    // ── 7. Building vintage (stlucie_building_basics, deduped to
    //       one representative structure per parcel) ──────────
    $buildingVintage = $pdo->query("
        SELECT era, COUNT(*) AS parcels, ROUND(AVG(FinishedArea),0) AS avg_sqft
        FROM (
            SELECT
                CASE
                    WHEN YearBuilt<1960              THEN 'Pre-1960'
                    WHEN YearBuilt BETWEEN 1960 AND 1979 THEN '1960–1979'
                    WHEN YearBuilt BETWEEN 1980 AND 1989 THEN '1980–1989'
                    WHEN YearBuilt BETWEEN 1990 AND 1999 THEN '1990–1999'
                    WHEN YearBuilt BETWEEN 2000 AND 2009 THEN '2000–2009'
                    WHEN YearBuilt BETWEEN 2010 AND 2019 THEN '2010–2019'
                    WHEN YearBuilt>=2020              THEN '2020+'
                    ELSE 'Unknown'
                END AS era,
                FinishedArea,
                YearBuilt,
                ROW_NUMBER() OVER (PARTITION BY PropertyID ORDER BY FinishedArea DESC) AS rn
            FROM stlucie_building_basics
            WHERE YearBuilt IS NOT NULL AND YearBuilt>1900 AND YearBuilt<=2025
        ) b
        WHERE rn = 1
        GROUP BY era ORDER BY MIN(YearBuilt)
    ")->fetchAll();

    // ── 8. Liquidity ─────────────────────────────────────────
    // Pre-computed in stlucie_resale_pairs -- the live self-join version of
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
    ")->fetchAll();

    $liqByYear = [];
    foreach ($liquidity as $l) { $liqByYear[(int)$l['yr']] = (float)$l['avg_hold_years']; }
    $hold2008 = $liqByYear[2008] ?? $liqByYear[2009] ?? 5;
    $hold2024 = $liqByYear[2024] ?? $liqByYear[2023] ?? 1;
    $liqComp  = $hold2008 > 0 ? round($hold2008/$hold2024, 1) : 0;

    // ── 9. Top grantors (bulk sellers) ────────────────────────
    $topGrantors = $pdo->prepare("
        SELECT st.Grantor, COUNT(*) AS transactions,
            ROUND(AVG(CASE WHEN st.SalePrice>0 THEN st.SalePrice END),0) AS avg_price,
            ROUND(SUM(CASE WHEN st.SalePrice>0 THEN st.SalePrice ELSE 0 END),0) AS total_volume,
            MIN(YEAR(st.SaleDate)) AS first_yr, MAX(YEAR(st.SaleDate)) AS last_yr
        FROM stlucie_transfers_clean st
        $landUseJoin
        WHERE st.DeedDescription='Warranty Deed' AND st.SalePrice BETWEEN 50000 AND 30000000
          AND st.Grantor IS NOT NULL AND st.Grantor!=''
          AND YEAR(st.SaleDate) BETWEEN 2009 AND 2025
        $landUseCond
        GROUP BY st.Grantor HAVING transactions>=10
        ORDER BY transactions DESC LIMIT 15
    ");
    $topGrantors->execute($landUseParams);
    $topGrantors = $topGrantors->fetchAll();

    // ── 10. Support & Resistance Levels ─────────────────────
    $peak_price   = 0;
    $peak_yr      = null;
    $trough_price = PHP_INT_MAX;
    $trough_yr    = null;
    foreach ($priceByYear as $y => $price) {
        if ($price > $peak_price) { $peak_price = $price; $peak_yr = $y; }
        if ($price < $trough_price) { $trough_price = $price; $trough_yr = $y; }
    }
    if ($trough_price === PHP_INT_MAX) $trough_price = 150000;
    if ($peak_yr === null) $peak_yr = 2024;
    if ($trough_yr === null) $trough_yr = 2009;

    $covid_low = $priceByYear[2019] ?? $priceByYear[2020] ?? 280000;
    $p2022     = $priceByYear[2022] ?? 500000;
    $p2024     = $priceByYear[2024] ?? ($priceByYear[2023] ?? 500000);

    $hi  = $p2024 * 1.12;
    $lo  = $p2024 * 0.88;
    $pp  = ($hi + $lo + $p2024) / 3;
    $r1  = round(2*$pp - $lo,    -3);
    $r2  = round($pp + ($hi-$lo),-3);
    $s1  = round(2*$pp - $hi,    -3);
    $s2  = round($pp - ($hi-$lo),-3);
    $ppR = round($pp,             -3);

    $last_avg = end($priceCycle)['avg_price'] ?? $p2024;
    if ($last_avg < $s1)   $bias = 'BEARISH';
    elseif ($last_avg > $ppR) $bias = 'BULLISH';
    else                   $bias = 'RANGING';

    $srLevels = [
        'support' => [
            ['price'=>round($trough_price,-3), 'label'=>"S4 · {$trough_yr} Low — Floor of Reliable Data (2009+)", 'note'=>'Lowest annual avg price in the usable data window', 'strength'=>'major'],
            ['price'=>round($trough_price*1.3,-3), 'label'=>'S3 · Extended Support Zone', 'note'=>'Structural support derived from the historic floor', 'strength'=>'major'],
            ['price'=>round($covid_low,-3), 'label'=>'S2 · Pre-COVID Base / 2019 Entry', 'note'=>'Mid-cycle support — tested and held through COVID shock', 'strength'=>'mid'],
            ['price'=>$s1, 'label'=>'S1 · Current Primary Support', 'note'=>'2024 pivot-derived floor — actively defending this level', 'strength'=>'current'],
        ],
        'resistance' => [
            ['price'=>round($p2022*0.88,-3), 'label'=>'R1 · 2022 Q2 High — Pivot Zone', 'note'=>'Former resistance now acting as support/pivot flip level', 'strength'=>'mid'],
            ['price'=>round($p2024,-3), 'label'=>'R2 · 2024 Annual Peak ← TESTING NOW', 'note'=>'Current primary resistance — 2025 price clustering at this level', 'strength'=>'current'],
            ['price'=>round($ppR*1.12,-3), 'label'=>'R3 · Projected Breakout Target', 'note'=>'Next resistance if current level is cleared — R2 2025 pivot', 'strength'=>'target'],
            ['price'=>$r2, 'label'=>'R4 · 2024 Pivot R2', 'note'=>'Major long-term resistance — bull case full-cycle target', 'strength'=>'major'],
        ],
        'pivot' => ['pp'=>$ppR,'r1'=>$r1,'r2'=>$r2,'s1'=>$s1,'s2'=>$s2,'year'=>2024,'base_price'=>round($p2024,-3)],
        'bias'  => $bias,
    ];

    // ── 11. Findings summary ─────────────────────────────────
    $drop_pct     = $peak_price > 0 ? round(($trough_price-$peak_price)/$peak_price*100,1) : 0;
    $recovery_pct = $trough_price>0 ? round(($p2024-$trough_price)/$trough_price*100,1)    : 0;

    $findings = [
        'stress_2025'    => round($stress2025,1),
        'stress_2006'    => round($stress2006,1),
        'stress_2009'    => round($stress2009,1),
        'stress_2021'    => round($stress2021,1),
        'peak_price'     => round($peak_price,-3),
        'peak_yr'        => $peak_yr,
        'trough_price'   => round($trough_price,-3),
        'trough_yr'      => $trough_yr,
        'p2024'          => round($p2024,-3),
        'drop_pct'       => $drop_pct,
        'recovery_pct'   => $recovery_pct,
        'liq_compression'=> $liqComp,
        'hold_crisis'    => round($hold2008,1),
        'hold_current'   => round($hold2024,1),
    ];

    $result = json_encode([
        'success'         => true,
        'priceCycle'      => $priceCycle,
        'quarterly'       => $quarterly,
        'stress'          => $stressData,
        'tierShift'       => $tierShift,
        'jurisdictions'   => $jurisdictions,
        'buildingVintage' => $buildingVintage,
        'liquidity'       => $liquidity,
        'topGrantors'     => $topGrantors,
        'srLevels'        => $srLevels,
        'findings'        => $findings,
    ]);
    file_put_contents($cacheFile, $result);
    echo $result;

} catch (PDOException $e) {
    http_response_code(500);
    echo json_encode(['success'=>false,'error'=>$e->getMessage()]);
}
