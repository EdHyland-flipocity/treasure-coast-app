<?php
header('Content-Type: application/json');
require_once __DIR__ . '/../includes/db.php';
set_time_limit(30);
ini_set('memory_limit', '128M');

$mode = trim($_GET['mode'] ?? 'search');

try {
    $pdo = getDBConnection();
    $pdo->exec("SET SESSION sql_mode=''");

    if ($mode === 'search') {
        $q = trim($_GET['q'] ?? '');
        if (strlen($q) < 2) {
            echo json_encode(['success' => true, 'buildings' => []]);
            exit;
        }
        $stmt = $pdo->prepare("
            SELECT name, address, city, unit_count, county FROM (
                SELECT SubdivisionDescription COLLATE utf8mb4_unicode_ci as name,
                    SiteAddress COLLATE utf8mb4_unicode_ci as address,
                    SitusCity COLLATE utf8mb4_unicode_ci as city,
                    COUNT(*) as unit_count, 'Martin' as county
                FROM martin_parcels
                WHERE LandUseCode = '0400' AND SubdivisionDescription LIKE :q1
                GROUP BY SubdivisionDescription, SiteAddress, SitusCity
                HAVING unit_count >= 5

                UNION ALL

                SELECT p.SubdivisionName as name, MIN(p.SiteAddress) as address, MIN(sl.Jurisdiction) as city,
                    COUNT(*) as unit_count, 'St. Lucie' as county
                FROM stlucie_parcels p
                LEFT JOIN stlucie_site_location sl ON sl.PropertyID = p.PropertyID
                WHERE p.LandUse = '0400' AND p.SubdivisionName LIKE :q2
                GROUP BY p.SubdivisionName
                HAVING unit_count >= 5
            ) combined
            ORDER BY unit_count DESC
            LIMIT 15
        ");
        $stmt->execute([':q1' => '%' . $q . '%', ':q2' => '%' . $q . '%']);
        echo json_encode(['success' => true, 'buildings' => $stmt->fetchAll()]);
        exit;
    }

    if ($mode === 'building') {
        $name = trim($_GET['name'] ?? '');
        $county = trim($_GET['county'] ?? 'Martin');
        if ($name === '') {
            echo json_encode(['success' => false, 'error' => 'Missing building name']);
            exit;
        }

        if ($county === 'St. Lucie') {
            $stmt = $pdo->prepare("
                SELECT p.SubdivisionName as SubdivisionDescription, MIN(p.SiteAddress) as SiteAddress,
                    MIN(sl.Jurisdiction) as SitusCity, COUNT(*) as unit_count, MIN(p.PropertyID) as sample_property_id
                FROM stlucie_parcels p
                LEFT JOIN stlucie_site_location sl ON sl.PropertyID = p.PropertyID
                WHERE p.SubdivisionName = :name AND p.LandUse = '0400'
                GROUP BY p.SubdivisionName
            ");
            $stmt->execute([':name' => $name]);
            $info = $stmt->fetch();
            if (!$info) {
                echo json_encode(['success' => false, 'error' => 'Building not found']);
                exit;
            }
            $addr = $info['SiteAddress'];

            $stmt = $pdo->prepare("
                SELECT
                    COUNT(DISTINCT p.PropertyID) as total_units,
                    COUNT(DISTINCT CASE WHEN e.Exemption IN ('0500','0509','0550','0565','0600','0700','0750','0800') THEN p.PropertyID END) as homestead_units
                FROM stlucie_parcels p
                LEFT JOIN stlucie_exemptions e ON e.PropertyID = p.PropertyID
                WHERE p.SubdivisionName = :name AND p.LandUse = '0400' AND p.SiteAddress = :addr
            ");
            $stmt->execute([':name' => $name, ':addr' => $addr]);
            $occupancy = $stmt->fetch();

            $stmt = $pdo->prepare("
                SELECT
                    COUNT(DISTINCT p.PropertyID) as total_units,
                    COUNT(DISTINCT CASE WHEN o.StateProvince IS NOT NULL AND o.StateProvince != '' AND o.StateProvince != 'FL' THEN p.PropertyID END) as out_of_state_units
                FROM stlucie_parcels p
                LEFT JOIN stlucie_owners o ON o.PropertyID = p.PropertyID AND o.IsPrimaryFlag = 'True'
                WHERE p.SubdivisionName = :name AND p.LandUse = '0400' AND p.SiteAddress = :addr
            ");
            $stmt->execute([':name' => $name, ':addr' => $addr]);
            $absentee = $stmt->fetch();

            $stmt = $pdo->prepare("
                SELECT YEAR(t.SaleDate) as yr,
                    COUNT(*) as sales,
                    ROUND(AVG(CASE WHEN t.NALCodeDescription LIKE 'Qual%' THEN t.SalePrice END), 0) as avg_price,
                    SUM(CASE WHEN t.NALCodeDescription LIKE 'Dis%' OR t.NALCodeDescription LIKE 'D2%' THEN 1 ELSE 0 END) as nominal_transfers
                FROM stlucie_transfers t
                JOIN stlucie_parcels p ON p.PropertyID = t.PropertyID
                WHERE p.SubdivisionName = :name AND p.LandUse = '0400' AND p.SiteAddress = :addr
                AND t.SaleDate IS NOT NULL AND t.NALCodeDescription NOT LIKE '%DO NOT USE%'
                AND YEAR(t.SaleDate) BETWEEN 2015 AND 2025
                GROUP BY YEAR(t.SaleDate)
                ORDER BY yr
            ");
            $stmt->execute([':name' => $name, ':addr' => $addr]);
            $priceTrend = $stmt->fetchAll();
            $stmt = $pdo->prepare("
                SELECT p.PropertyID, sl.UnitNumber as CondoUnit,
                    CONCAT(o.OwnerFirstName, ' ', o.OwnerLastName) as Owner1, o.City as MailCity, o.StateProvince as MailState,
                    t.SaleDate as last_sale_date, t.SalePrice as last_sale_price
                FROM stlucie_parcels p
                LEFT JOIN stlucie_site_location sl ON sl.PropertyID = p.PropertyID
                LEFT JOIN stlucie_owners o ON o.PropertyID = p.PropertyID AND o.IsPrimaryFlag = 'True'
                LEFT JOIN (
                    SELECT PropertyID, SaleDate, SalePrice,
                        ROW_NUMBER() OVER (PARTITION BY PropertyID ORDER BY SaleDate DESC, SalePrice DESC) as rn
                    FROM stlucie_transfers
                WHERE NALCodeDescription NOT LIKE '%DO NOT USE%'
                ) t ON t.PropertyID = p.PropertyID AND t.rn = 1
                WHERE p.SubdivisionName = :name AND p.LandUse = '0400' AND p.SiteAddress = :addr
                ORDER BY sl.UnitNumber
                LIMIT 100
            ");
            $stmt->execute([':name' => $name, ':addr' => $addr]);
            $roster = $stmt->fetchAll();

        } else {
            $stmt = $pdo->prepare("
                SELECT SubdivisionDescription, SiteAddress, SitusCity,
                    COUNT(*) as unit_count,
                    MIN(PropertyID) as sample_property_id
                FROM martin_parcels
                WHERE SubdivisionDescription = :name AND LandUseCode = '0400'
                GROUP BY SubdivisionDescription, SiteAddress, SitusCity
            ");
            $stmt->execute([':name' => $name]);
            $info = $stmt->fetch();
            if (!$info) {
                echo json_encode(['success' => false, 'error' => 'Building not found']);
                exit;
            }
            $addr = $info['SiteAddress'];
            $stmt = $pdo->prepare("
                SELECT
                    COUNT(DISTINCT p.PropertyID) as total_units,
                    COUNT(DISTINCT e.PropertyID) as homestead_units
                FROM martin_parcels p
                LEFT JOIN martin_exemptions e
                    ON e.PropertyID = p.PropertyID
                    AND e.Exemption = '01'
                    AND e.YearID = (SELECT MAX(YearID) FROM martin_exemptions)
                WHERE p.SubdivisionDescription = :name AND p.LandUseCode = '0400' AND p.SiteAddress = :addr
            ");
            $stmt->execute([':name' => $name, ':addr' => $addr]);
            $occupancy = $stmt->fetch();
            $stmt = $pdo->prepare("
                SELECT
                    COUNT(DISTINCT p.PropertyID) as total_units,
                    COUNT(DISTINCT CASE WHEN pm.MailState IS NOT NULL AND pm.MailState != 'FL' THEN p.PropertyID END) as out_of_state_units
                FROM martin_parcels p
                LEFT JOIN martin_parcel_mailing pm ON pm.PropertyID = p.PropertyID
                WHERE p.SubdivisionDescription = :name AND p.LandUseCode = '0400' AND p.SiteAddress = :addr
            ");
            $stmt->execute([':name' => $name, ':addr' => $addr]);
            $absentee = $stmt->fetch();
            $stmt = $pdo->prepare("
                SELECT YEAR(t.SaleDate) as yr,
                    COUNT(*) as sales,
                    ROUND(AVG(CASE WHEN t.SalePrice > 100 THEN t.SalePrice END), 0) as avg_price,
                    SUM(CASE WHEN t.SalePrice <= 100 THEN 1 ELSE 0 END) as nominal_transfers
                FROM martin_transfers t
                JOIN martin_parcels p ON p.PropertyID = t.PropertyID
                WHERE p.SubdivisionDescription = :name AND p.LandUseCode = '0400' AND p.SiteAddress = :addr
                AND t.SaleDate IS NOT NULL AND YEAR(t.SaleDate) BETWEEN 2015 AND 2025
                GROUP BY YEAR(t.SaleDate)
                ORDER BY yr
            ");
            $stmt->execute([':name' => $name, ':addr' => $addr]);
            $priceTrend = $stmt->fetchAll();
            $stmt = $pdo->prepare("
                SELECT p.PropertyID, p.CondoUnit,
                    pm.Owner1, pm.MailCity, pm.MailState,
                    t.SaleDate as last_sale_date, t.SalePrice as last_sale_price
                FROM martin_parcels p
                LEFT JOIN martin_parcel_mailing pm ON pm.PropertyID = p.PropertyID
                LEFT JOIN (
                    SELECT PropertyID, SaleDate, SalePrice,
                        ROW_NUMBER() OVER (PARTITION BY PropertyID ORDER BY SaleDate DESC, SalePrice DESC) as rn
                    FROM martin_transfers
                    WHERE SalePrice > 100 AND SaleDate != '1901-01-01'
                ) t ON t.PropertyID = p.PropertyID AND t.rn = 1
                WHERE p.SubdivisionDescription = :name AND p.LandUseCode = '0400' AND p.SiteAddress = :addr
                ORDER BY p.CondoUnit
                LIMIT 100
            ");
            $stmt->execute([':name' => $name, ':addr' => $addr]);
            $roster = $stmt->fetchAll();
        }

        // Single-entity concentration check (Fannie Mae/Freddie Mac warrantability:
        // no single owner may exceed 10% of units, or 20% for buildings with 20 or fewer units)
        if ($county === 'St. Lucie') {
            $ownStmt = $pdo->prepare("
                SELECT o.OwnerFirstName, o.OwnerLastName, o.Street1 as MailAddress
                FROM stlucie_parcels p
                JOIN stlucie_owners o ON o.PropertyID = p.PropertyID AND o.IsPrimaryFlag = 'True'
                WHERE p.SubdivisionName = :name AND p.LandUse = '0400' AND p.SiteAddress = :addr
            ");
        } else {
            $ownStmt = $pdo->prepare("
                SELECT o.OwnerFirstName, o.OwnerLastName, pm.MailAddress
                FROM martin_parcels p
                JOIN martin_owners o ON o.PropertyID = p.PropertyID AND o.IsPrimaryFlag = '1'
                LEFT JOIN martin_parcel_mailing pm ON pm.PropertyID = p.PropertyID
                WHERE p.SubdivisionDescription = :name AND p.LandUseCode = '0400' AND p.SiteAddress = :addr
            ");
        }
        $ownStmt->execute([':name' => $name, ':addr' => $addr]);
        $ownerGroups = [];
        $EXCLUDED_OWNER_NAMES = ['RESIDENT', 'OCCUPANT', 'UNKNOWN', 'VACANT', 'PROPERTY OWNER', 'CURRENT OWNER', 'HOMEOWNER'];
        foreach ($ownStmt->fetchAll() as $r) {
            $first = trim($r['OwnerFirstName'] ?? '');
            $last = trim($r['OwnerLastName'] ?? '');
            if ($last === '') continue;
            if (in_array(strtoupper($last), $EXCLUDED_OWNER_NAMES)) continue;
            if ($first === '') {
                $key = strtoupper($last);
                $display = $last;
            } else {
                $addr = strtoupper(trim($r['MailAddress'] ?? ''));
                $key = strtoupper($first . ' ' . $last) . '|' . $addr;
                $display = $first . ' ' . $last;
            }
            if (!isset($ownerGroups[$key])) $ownerGroups[$key] = ['display' => $display, 'units' => 0];
            $ownerGroups[$key]['units']++;
        }
        $totalConcUnits = array_sum(array_column($ownerGroups, 'units'));
        $topOwner = null;
        foreach ($ownerGroups as $g) {
            if ($topOwner === null || $g['units'] > $topOwner['units']) $topOwner = $g;
        }
        // Single-entity concentration thresholds per Fannie Mae Selling Guide B4-2.2-02
        // See docs/COMPLIANCE_RULES.md for sourcing, verification date, and review schedule.
        $topPct = ($totalConcUnits > 0 && $topOwner) ? round($topOwner['units'] / $totalConcUnits * 100, 1) : 0;
        if ($totalConcUnits > 20) {
            $ruleBasis = 'percentage';
            $thresholdPct = 20;
            $thresholdUnits = null;
            $atRisk = $topOwner ? ($topPct > $thresholdPct) : false;
        } elseif ($totalConcUnits >= 5) {
            $ruleBasis = 'unit_count';
            $thresholdPct = null;
            $thresholdUnits = 2;
            $atRisk = $topOwner ? ($topOwner['units'] > $thresholdUnits) : false;
        } else {
            $ruleBasis = 'waived';
            $thresholdPct = null;
            $thresholdUnits = null;
            $atRisk = false;
        }
        $concentration = [
            'top_owner_name' => $topOwner['display'] ?? null,
            'top_owner_units' => $topOwner['units'] ?? 0,
            'top_owner_pct' => $topPct,
            'rule_basis' => $ruleBasis,
            'threshold_pct' => $thresholdPct,
            'threshold_units' => $thresholdUnits,
            'total_units_checked' => $totalConcUnits,
            'at_risk' => $atRisk,
        ];
        echo json_encode([
            'success'      => true,
            'info'         => $info,
            'occupancy'    => $occupancy,
            'absentee'     => $absentee,
            'priceTrend'   => $priceTrend,
            'roster'       => $roster,
            'concentration' => $concentration,
        ]);
        exit;
    }
    if ($mode === 'new_owners') {
        $name = trim($_GET['name'] ?? '');
        $county = trim($_GET['county'] ?? 'Martin');
        $days = max(7, min(365, (int)($_GET['days'] ?? 90)));
        if ($name === '') {
            echo json_encode(['success' => false, 'error' => 'Missing building name']);
            exit;
        }

        if ($county === 'St. Lucie') {
            $stmt = $pdo->prepare("
                SELECT sl.UnitNumber as CondoUnit, t.SaleDate, t.SalePrice,
                    CONCAT(o.OwnerFirstName, ' ', o.OwnerLastName) as new_owner,
                    o.City as MailCity, o.StateProvince as MailState
                FROM stlucie_transfers t
                JOIN stlucie_parcels p ON p.PropertyID = t.PropertyID
                LEFT JOIN stlucie_site_location sl ON sl.PropertyID = t.PropertyID
                LEFT JOIN stlucie_owners o ON o.PropertyID = t.PropertyID AND o.IsPrimaryFlag = 'True'
                WHERE p.SubdivisionName = :name AND p.LandUse = '0400'
                AND t.NALCodeDescription NOT LIKE '%DO NOT USE%'
                AND t.SaleDate >= DATE_SUB(CURDATE(), INTERVAL :days DAY)
                ORDER BY t.SaleDate DESC
                LIMIT 50
            ");
            $stmt->bindValue(':name', $name);
            $stmt->bindValue(':days', $days, PDO::PARAM_INT);
            $stmt->execute();
            echo json_encode(['success' => true, 'newOwners' => $stmt->fetchAll(), 'days' => $days]);
            exit;
        }

        $stmt = $pdo->prepare("
            SELECT p.CondoUnit, t.SaleDate, t.SalePrice, t.Grantee as new_owner,
                pm.MailCity, pm.MailState
            FROM martin_transfers t
            JOIN martin_parcels p ON p.PropertyID = t.PropertyID
            LEFT JOIN martin_parcel_mailing pm ON pm.PropertyID = t.PropertyID
            WHERE p.SubdivisionDescription = :name AND p.LandUseCode = '0400'
            AND t.SalePrice > 100 AND t.SaleDate != '1901-01-01'
            AND t.SaleDate >= DATE_SUB(CURDATE(), INTERVAL :days DAY)
            ORDER BY t.SaleDate DESC
            LIMIT 50
        ");
        $stmt->bindValue(':name', $name);
        $stmt->bindValue(':days', $days, PDO::PARAM_INT);
        $stmt->execute();
        echo json_encode(['success' => true, 'newOwners' => $stmt->fetchAll(), 'days' => $days]);
        exit;
    }
    if ($mode === 'motivated_sellers') {
        $name = trim($_GET['name'] ?? '');
        $county = trim($_GET['county'] ?? 'Martin');
        if ($name === '') {
            echo json_encode(['success' => false, 'error' => 'Missing building name']);
            exit;
        }
        if ($county === 'St. Lucie') {
            $stmt = $pdo->prepare("
                SELECT ms.ParcelID, sl.UnitNumber as CondoUnit, ms.CurrentOwner,
                    ms.SalePrice, ms.JustValue, ms.PremiumPaid,
                    ms.score, ms.score_reasons, ms.yr_bought, ms.days_held,
                    ms.is_llc_owner, ms.Homestead, ms.MailState
                FROM martin_motivated_sellers ms
                JOIN stlucie_parcels p ON p.PropertyID = ms.PropertyID
                LEFT JOIN stlucie_site_location sl ON sl.PropertyID = ms.PropertyID
                WHERE p.SubdivisionName = :name AND ms.LUC = '0400' AND ms.county = 'St. Lucie'
                AND ms.score >= 40
                ORDER BY ms.score DESC
                LIMIT 50
            ");
            $stmt->execute([':name' => $name]);
            echo json_encode(['success' => true, 'sellers' => $stmt->fetchAll()]);
            exit;
        }
        $stmt = $pdo->prepare("
            SELECT ms.ParcelID, p.CondoUnit, ms.CurrentOwner,
                ms.SalePrice, ms.JustValue, ms.PremiumPaid,
                ms.score, ms.score_reasons, ms.yr_bought, ms.days_held,
                ms.is_llc_owner, ms.Homestead, ms.MailState
            FROM martin_motivated_sellers ms
            JOIN martin_parcels p ON p.ParcelID = ms.ParcelID
            WHERE p.SubdivisionDescription = :name AND ms.LUC = '0400' AND ms.county = 'Martin'
            AND ms.score >= 40
            ORDER BY ms.score DESC
            LIMIT 50
        ");
        $stmt->execute([':name' => $name]);
        echo json_encode(['success' => true, 'sellers' => $stmt->fetchAll()]);
        exit;
    }
    if ($mode === 'condo_matches') {
        $name = trim($_GET['name'] ?? '');
        $county = trim($_GET['county'] ?? 'Martin');
        if ($name === '') {
            echo json_encode(['success' => false, 'error' => 'Missing building name']);
            exit;
        }

        if ($county === 'St. Lucie') {
            $stmt = $pdo->prepare("
                SELECT ms.ParcelID, sl.UnitNumber as CondoUnit, ms.CurrentOwner,
                    ms.SalePrice, ms.SiteCity, ms.price_tier,
                    ms.score, ms.score_reasons
                FROM martin_motivated_sellers ms
                JOIN stlucie_parcels p ON p.PropertyID = ms.PropertyID
                LEFT JOIN stlucie_site_location sl ON sl.PropertyID = ms.PropertyID
                WHERE p.SubdivisionName = :name AND ms.LUC = '0400' AND ms.county = 'St. Lucie'
                AND ms.score >= 40
                ORDER BY ms.score DESC
                LIMIT 50
            ");
            $stmt->execute([':name' => $name]);
            $sellers = $stmt->fetchAll();
            $allBuyers = $pdo->query("
                SELECT BuyerName, IsEntity, PurchasesSince2020, LastBuy,
                    AvgPrice, MinPrice, MaxPrice, PriceTier,
                    PrimaryCity, Cities, BuyScore, MailState
                FROM martin_motivated_buyers
                WHERE LandUsePreference = '0400 Residential Condo'
                AND BuyScore >= 30 AND county = 'St. Lucie'
                ORDER BY BuyScore DESC
            ")->fetchAll();
            foreach ($sellers as &$s) {
                $sCity  = $s['SiteCity'];
                $sPrice = floatval($s['SalePrice']);
                $scored = [];
                foreach ($allBuyers as $b) {
                    $ms = 0;
                    if ($b['PrimaryCity'] === $sCity || strpos($b['Cities'] ?? '', $sCity) !== false) $ms += 40;
                    if ($b['MinPrice'] <= $sPrice && $b['MaxPrice'] >= $sPrice) {
                        $mid = ($b['MinPrice'] + $b['MaxPrice']) / 2;
                        $range = max($b['MaxPrice'] - $b['MinPrice'], 1);
                        $closeness = 1 - (abs($sPrice - $mid) / ($range / 2));
                        $ms += 20 + round(20 * max(0, $closeness));
                    } else {
                        $gap = $sPrice < $b['MinPrice'] ? $b['MinPrice'] - $sPrice : $sPrice - $b['MaxPrice'];
                        if ($gap <= 25000) $ms += 10;
                    }
                    $lastBuy = $b['LastBuy'] ? strtotime($b['LastBuy']) : 0;
                    $ms += $lastBuy > strtotime('-12 months') ? 10 : 5;
                    if ($b['BuyScore'] >= 70) $ms += 10;
                    if ($ms >= 30) $scored[] = array_merge($b, ['match_score' => $ms]);
                }
                usort($scored, fn($a, $b) => $b['match_score'] - $a['match_score']);
                $s['matched_buyers'] = array_slice($scored, 0, 3);
            }
            echo json_encode([
                'success' => true,
                'sellers' => $sellers,
                'total_condo_buyers' => count($allBuyers),
                'methodology_note' => 'St. Lucie buyer profiles are based on current multi-property holdings, not full purchase history (see docs/DATA_QUALITY_LESSONS.md).',
            ]);
            exit;
        }

        $stmt = $pdo->prepare("
            SELECT ms.ParcelID, p.CondoUnit, ms.CurrentOwner,
                ms.SalePrice, ms.SiteCity, ms.price_tier,
                ms.score, ms.score_reasons
            FROM martin_motivated_sellers ms
            JOIN martin_parcels p ON p.ParcelID = ms.ParcelID
            WHERE p.SubdivisionDescription = :name AND ms.LUC = '0400' AND ms.county = 'Martin'
            AND ms.score >= 40
            ORDER BY ms.score DESC
            LIMIT 50
        ");
        $stmt->execute([':name' => $name]);
        $sellers = $stmt->fetchAll();
        $allBuyers = $pdo->query("
            SELECT BuyerName, IsEntity, PurchasesSince2020, LastBuy,
                AvgPrice, MinPrice, MaxPrice, PriceTier,
                PrimaryCity, Cities, BuyScore, MailState
            FROM martin_motivated_buyers
            WHERE LandUsePreference = '0400 Residential Condo'
            AND BuyScore >= 30 AND county = 'Martin'
            ORDER BY BuyScore DESC
        ")->fetchAll();
        foreach ($sellers as &$s) {
            $sCity  = $s['SiteCity'];
            $sTier  = $s['price_tier'];
            $sPrice = floatval($s['SalePrice']);
            $scored = [];
            foreach ($allBuyers as $b) {
                $ms = 0;
                if ($b['PrimaryCity'] === $sCity || strpos($b['Cities'] ?? '', $sCity) !== false) $ms += 40;
                if ($b['MinPrice'] <= $sPrice && $b['MaxPrice'] >= $sPrice) {
                    $mid = ($b['MinPrice'] + $b['MaxPrice']) / 2;
                    $range = max($b['MaxPrice'] - $b['MinPrice'], 1);
                    $closeness = 1 - (abs($sPrice - $mid) / ($range / 2));
                    $ms += 20 + round(20 * max(0, $closeness));
                } else {
                    $gap = $sPrice < $b['MinPrice'] ? $b['MinPrice'] - $sPrice : $sPrice - $b['MaxPrice'];
                    if ($gap <= 25000) $ms += 10;
                }
                $lastBuy = $b['LastBuy'] ? strtotime($b['LastBuy']) : 0;
                $ms += $lastBuy > strtotime('-12 months') ? 10 : 5;
                if ($b['BuyScore'] >= 70) $ms += 10;
                if ($ms >= 30) $scored[] = array_merge($b, ['match_score' => $ms]);
            }
            usort($scored, fn($a, $b) => $b['match_score'] - $a['match_score']);
            $s['matched_buyers'] = array_slice($scored, 0, 3);
        }
        echo json_encode([
            'success' => true,
            'sellers' => $sellers,
            'total_condo_buyers' => count($allBuyers),
        ]);
        exit;
    }
    if ($mode === 'owner_portfolio') {
        $name = trim($_GET['name'] ?? '');
        $county = trim($_GET['county'] ?? 'Martin');
        if ($name === '') {
            echo json_encode(['success' => false, 'error' => 'Missing building name']);
            exit;
        }
if ($county === 'St. Lucie') {
    $excludedNames = ['RESIDENT', 'OCCUPANT', 'UNKNOWN', 'VACANT', 'PROPERTY OWNER', 'CURRENT OWNER', 'HOMEOWNER'];

    $stmt = $pdo->prepare("
        SELECT o.OwnerFirstName, o.OwnerLastName, o.Street1
        FROM stlucie_parcels p
        JOIN stlucie_owners o ON o.PropertyID = p.PropertyID AND o.IsPrimaryFlag = 'True'
        WHERE p.SubdivisionName = :name AND p.LandUse = '0400'
    ");
    $stmt->execute([':name' => $name]);
    $rows = $stmt->fetchAll();

    $totalUnits = count($rows);
    $groups = [];

    foreach ($rows as $r) {
        $first = trim($r['OwnerFirstName'] ?? '');
        $last  = trim($r['OwnerLastName'] ?? '');

        if (in_array(strtoupper($first), $excludedNames, true) ||
            in_array(strtoupper($last), $excludedNames, true)) {
            continue;
        }

        if ($first === '') {
            if ($last === '') continue;
            $canon = strtoupper($last);
            $display = $last;
            $type = 'Entity';
            $addr = '';
        } else {
            if ($last === '') continue;
            $addr = strtoupper(trim($r['Street1'] ?? ''));
            if ($addr === '') continue;
            $canon = strtoupper($first . ' ' . $last) . ' | ' . $addr;
            $display = $first . ' ' . $last;
            $type = 'Individual';
        }

        if (!isset($groups[$canon])) {
            $groups[$canon] = ['display' => $display, 'type' => $type, 'addr' => $addr, 'units_in_building' => 0];
        }
        $groups[$canon]['units_in_building']++;
    }

    $owners = [];
    foreach ($groups as $canon => $g) {
        $countyWide = $g['units_in_building'];
        $isBulk = false;

        if ($g['units_in_building'] >= 2) {
            if ($g['type'] === 'Entity') {
                $cw = $pdo->prepare("
                    SELECT COUNT(*) FROM stlucie_owners o
                    JOIN stlucie_parcels p ON p.PropertyID = o.PropertyID
                    WHERE o.IsPrimaryFlag = 'True'
                      AND o.OwnerFirstName = ''
                      AND UPPER(o.OwnerLastName) = ?
                ");
                $cw->execute([strtoupper($g['display'])]);
            } else {
                [$fn, $ln] = array_pad(explode(' ', $g['display'], 2), 2, '');
                $cw = $pdo->prepare("
                    SELECT COUNT(*) FROM stlucie_owners o
                    JOIN stlucie_parcels p ON p.PropertyID = o.PropertyID
                    WHERE o.IsPrimaryFlag = 'True'
                      AND UPPER(o.OwnerFirstName) = ?
                      AND UPPER(o.OwnerLastName) = ?
                      AND UPPER(o.Street1) = ?
                ");
                $cw->execute([strtoupper($fn), strtoupper($ln), $g['addr']]);
            }
            $countyWide = (int) $cw->fetchColumn();
            $isBulk = $countyWide >= 2;
        }

        $owners[] = [
            'display_name' => $g['display'],
            'entity_type' => $g['type'],
            'units_in_building' => $g['units_in_building'],
            'pct_of_building' => $totalUnits > 0 ? round($g['units_in_building'] / $totalUnits * 100, 1) : 0,
            'is_bulk_owner' => $isBulk,
            'county_wide_parcels' => $countyWide,
            'counties_list' => 'St. Lucie',
        ];
    }

    usort($owners, fn($a, $b) => $b['units_in_building'] - $a['units_in_building']);

    echo json_encode([
        'success' => true,
        'total_units' => $totalUnits,
        'unique_owners' => count($owners),
        'owners' => $owners,
    ]);
    exit;
}        

        $stmt = $pdo->prepare("
            SELECT o.OwnerType, o.OwnerFirstName, o.OwnerLastName, m.MailAddress
            FROM martin_parcels p
            JOIN martin_owners o ON o.PropertyID = p.PropertyID AND o.IsPrimaryFlag = '1'
            LEFT JOIN martin_parcel_mailing m ON m.PropertyID = p.PropertyID
            WHERE p.SubdivisionDescription = :name AND p.LandUseCode = '0400'
        ");
        $stmt->execute([':name' => $name]);
        $rows = $stmt->fetchAll();

        $totalUnits = count($rows);
        $groups = [];

        foreach ($rows as $r) {
            if (in_array($r['OwnerType'], ['Organization', 'Trust'])) {
                $last = trim($r['OwnerLastName'] ?? '');
                if ($last === '') continue;
                $canon = strtoupper($last);
                $display = $last;
                $type = $r['OwnerType'];
            } else {
                $first = trim($r['OwnerFirstName'] ?? '');
                $last = trim($r['OwnerLastName'] ?? '');
                if ($first === '' || $last === '') continue;
                $addr = strtoupper(trim($r['MailAddress'] ?? ''));
                if ($addr === '') continue;
                $canon = strtoupper($first . ' ' . $last) . ' | ' . $addr;
                $display = $first . ' ' . $last;
                $type = 'Individual';
            }
            if (!isset($groups[$canon])) {
                $groups[$canon] = ['display' => $display, 'type' => $type, 'units_in_building' => 0];
            }
            $groups[$canon]['units_in_building']++;
        }

        $entStmt = $pdo->prepare("
            SELECT county_count, counties_list, mart_parcels, total_txn
            FROM entity_intelligence WHERE canonical_name = :cn
        ");
        $owners = [];
        foreach ($groups as $canon => $g) {
            $entStmt->execute([':cn' => $canon]);
            $ent = $entStmt->fetch();
            $owners[] = [
                'display_name' => $g['display'],
                'entity_type' => $g['type'],
                'units_in_building' => $g['units_in_building'],
                'pct_of_building' => $totalUnits > 0 ? round($g['units_in_building'] / $totalUnits * 100, 1) : 0,
                'is_bulk_owner' => $ent && (int)$ent['mart_parcels'] >= 2,
                'county_wide_parcels' => $ent ? (int)$ent['mart_parcels'] : $g['units_in_building'],
                'counties_list' => $ent ? $ent['counties_list'] : 'Martin',
            ];
        }

        usort($owners, fn($a, $b) => $b['units_in_building'] - $a['units_in_building']);

        echo json_encode([
            'success' => true,
            'total_units' => $totalUnits,
            'unique_owners' => count($owners),
            'owners' => $owners,
        ]);
        exit;
    }

    if ($mode === 'stress_index') {
        $name = trim($_GET['name'] ?? '');
        $county = trim($_GET['county'] ?? 'Martin');
        if ($name === '') {
            echo json_encode(['success' => false, 'error' => 'Missing building name']);
            exit;
        }

        if ($county === 'St. Lucie') {
            $stmt = $pdo->prepare("
                SELECT YEAR(t.SaleDate) as yr,
                    COUNT(*) as transactions,
                    SUM(CASE WHEN t.NALCodeDescription LIKE 'Dis%' OR t.NALCodeDescription LIKE 'D2%' THEN 1 ELSE 0 END) as nominal_transfers,
                    ROUND(SUM(CASE WHEN t.NALCodeDescription LIKE 'Dis%' OR t.NALCodeDescription LIKE 'D2%' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) as stress_pct
                FROM stlucie_transfers t
                JOIN stlucie_parcels p ON p.PropertyID = t.PropertyID
                WHERE p.SubdivisionName = :name AND p.LandUse = '0400'
                AND t.SaleDate IS NOT NULL AND t.NALCodeDescription NOT LIKE '%DO NOT USE%'
                AND YEAR(t.SaleDate) BETWEEN 2015 AND 2025
                GROUP BY YEAR(t.SaleDate)
                ORDER BY yr
            ");
            $stmt->execute([':name' => $name]);
            echo json_encode(['success' => true, 'stress' => $stmt->fetchAll()]);
            exit;
        }

        $stmt = $pdo->prepare("
            SELECT YEAR(t.SaleDate) as yr,
                COUNT(*) as transactions,
                SUM(CASE WHEN t.SalePrice <= 100 THEN 1 ELSE 0 END) as nominal_transfers,
                ROUND(SUM(CASE WHEN t.SalePrice <= 100 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) as stress_pct
            FROM martin_transfers t
            JOIN martin_parcels p ON p.PropertyID = t.PropertyID
            WHERE p.SubdivisionDescription = :name AND p.LandUseCode = '0400'
            AND t.SaleDate IS NOT NULL AND t.SaleDate != '1901-01-01'
            AND YEAR(t.SaleDate) BETWEEN 2015 AND 2025
            GROUP BY YEAR(t.SaleDate)
            ORDER BY yr
        ");
        $stmt->execute([':name' => $name]);
        echo json_encode(['success' => true, 'stress' => $stmt->fetchAll()]);
        exit;
    }
    echo json_encode(['success' => false, 'error' => 'Invalid mode']);
} catch (PDOException $e) {
    http_response_code(500);
    echo json_encode(['success' => false, 'error' => $e->getMessage()]);
}
