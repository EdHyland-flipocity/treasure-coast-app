<?php
require __DIR__ . '/../www/condo_dashboard/includes/db.php';
$pdo = getDBConnection();
$pdo->exec("SET SESSION group_concat_max_len = 1000000");

$mode = 'summary';
if (in_array('--preview', $argv)) $mode = 'preview';
if (in_array('--write', $argv)) $mode = 'write';

echo "=== Mode: $mode ===\n\n";

$EXCLUDED_ORG_NAMES = ['CONDOMINIUM HEADER', 'PROPERTY OWNER', 'CO-OP HEADER'];

echo "Aggregating organizations & trusts (2+ parcels)...\n";
$orgStmt = $pdo->query("
    SELECT UPPER(TRIM(o.OwnerLastName)) AS canon, o.OwnerType,
           COUNT(DISTINCT o.PropertyID) AS parcels,
           GROUP_CONCAT(DISTINCT o.PropertyID) AS ids
    FROM martin_owners o
    WHERE o.IsPrimaryFlag = '1' AND o.OwnerType IN ('Organization','Trust')
      AND o.OwnerLastName IS NOT NULL AND TRIM(o.OwnerLastName) != ''
    GROUP BY canon, o.OwnerType
    HAVING parcels >= 2
");
$orgGroups = [];
foreach ($orgStmt->fetchAll() as $row) {
    if (in_array($row['canon'], $EXCLUDED_ORG_NAMES)) continue;
    $orgGroups[] = [
        'canonical' => $row['canon'], 'display' => $row['canon'], 'type' => $row['OwnerType'],
        'parcels' => (int)$row['parcels'], 'ids' => explode(',', $row['ids']),
    ];
}
echo "  -> " . count($orgGroups) . " org/trust entities\n\n";

echo "Aggregating individuals (2+ parcels, name+address matched)...\n";
$indStmt = $pdo->query("
    SELECT UPPER(TRIM(CONCAT(o.OwnerFirstName,' ',o.OwnerLastName))) AS canon_name,
           UPPER(TRIM(m.MailAddress)) AS mail_addr,
           COUNT(DISTINCT o.PropertyID) AS parcels,
           GROUP_CONCAT(DISTINCT o.PropertyID) AS ids
    FROM martin_owners o
    JOIN martin_parcel_mailing m ON m.PropertyID = o.PropertyID
    WHERE o.IsPrimaryFlag = '1' AND o.OwnerType = 'Individual'
      AND o.OwnerFirstName IS NOT NULL AND TRIM(o.OwnerFirstName) != ''
      AND o.OwnerLastName IS NOT NULL AND TRIM(o.OwnerLastName) != ''
      AND m.MailAddress IS NOT NULL AND TRIM(m.MailAddress) != ''
    GROUP BY canon_name, mail_addr
    HAVING parcels >= 2
");
$indGroups = [];
foreach ($indStmt->fetchAll() as $row) {
    $canonical = $row['canon_name'] . ' | ' . $row['mail_addr'];
    $indGroups[] = [
        'canonical' => $canonical, 'display' => $row['canon_name'], 'type' => 'Individual',
        'parcels' => (int)$row['parcels'], 'ids' => explode(',', $row['ids']),
    ];
}
echo "  -> " . count($indGroups) . " individual entities\n\n";

$allGroups = array_merge($orgGroups, $indGroups);
echo "TOTAL bulk-owner entities to process: " . count($allGroups) . "\n\n";

if ($mode === 'summary') {
    echo "Re-run with --preview to see computed details for a sample, or --write to persist.\n";
    exit;
}

$checkExisting = $pdo->prepare("SELECT * FROM entity_intelligence WHERE canonical_name = :cn");

$insertStmt = $pdo->prepare("
    INSERT INTO entity_intelligence
        (canonical_name, display_name, entity_type, county_count, counties_list,
         mart_parcels, mart_first, mart_last, mart_vol_m, mart_avg,
         total_txn, total_vol_m, overall_avg, first_seen, last_seen)
    VALUES
        (:cn, :dn, :et, :cc, :cl,
         :mp, :mf, :ml, :mv, :ma,
         :tt, :tv, :oa, :fs, :ls)
");
$updateStmt = $pdo->prepare("
    UPDATE entity_intelligence SET
        entity_type = :et, county_count = :cc, counties_list = :cl,
        mart_parcels = :mp, mart_first = :mf, mart_last = :ml, mart_vol_m = :mv, mart_avg = :ma,
        total_txn = :tt, total_vol_m = :tv, overall_avg = :oa,
        first_seen = :fs, last_seen = :ls
    WHERE canonical_name = :cn
");

$COUNTY_TXN_COLS = ['sara_txn','mana_txn','stlu_txn','lee_txn','mart_txn','brev_txn'];
$COUNTY_VOL_COLS = ['sara_vol_m','mana_vol_m','stlu_vol_m','lee_vol_m','mart_vol_m','brev_vol_m'];
$COUNTY_FIRST_COLS = ['sara_first','mana_first','stlu_first','lee_first','mart_first','brev_first'];
$COUNTY_LAST_COLS = ['sara_last','mana_last','stlu_last','lee_last','mart_last','brev_last'];

$previewCount = 0;
$inserted = 0; $updated = 0; $skippedNoSales = 0;

if ($mode === 'write') $pdo->beginTransaction();

foreach ($allGroups as $g) {
    $propIds = $g['ids'];
    if (empty($propIds)) continue;

    $placeholders = implode(',', array_fill(0, count($propIds), '?'));
    $saleStmt = $pdo->prepare("
        SELECT MIN(SaleDate) AS first_d, MAX(SaleDate) AS last_d,
               SUM(SalePrice) AS vol, AVG(SalePrice) AS avg_p, COUNT(*) AS n
        FROM martin_parcel_last_sale
        WHERE PropertyID IN ($placeholders) AND SaleDate IS NOT NULL AND SaleDate != '1901-01-01'
    ");
    $saleStmt->execute($propIds);
    $sale = $saleStmt->fetch();

    if (!$sale || $sale['n'] == 0) { $skippedNoSales++; continue; }

    $martFirst = $sale['first_d'];
    $martLast = $sale['last_d'];
    $martVolM = round(($sale['vol'] ?? 0) / 1000000, 2);
    $martAvg = round($sale['avg_p'] ?? 0);
    $martParcels = count($propIds);

    $checkExisting->execute([':cn' => $g['canonical']]);
    $existing = $checkExisting->fetch();

    if ($existing) {
        $counties = array_filter(array_map('trim', explode(',', $existing['counties_list'] ?? '')));
        if (!in_array('Martin', $counties)) $counties[] = 'Martin';
        $countiesList = implode(',', $counties);
        $countyCount = count($counties);

        $totalTxn = $martParcels;
        $totalVolM = $martVolM;
        foreach ($COUNTY_VOL_COLS as $col) {
            if ($col !== 'mart_vol_m') $totalVolM += (float)($existing[$col] ?? 0);
        }
        foreach ($COUNTY_TXN_COLS as $col) {
            if ($col !== 'mart_txn') $totalTxn += (int)($existing[$col] ?? 0);
        }
        $overallAvg = $totalTxn > 0 ? round(($totalVolM * 1000000) / $totalTxn) : 0;

        $otherFirstCols = array_diff($COUNTY_FIRST_COLS, ['mart_first']);
        $otherLastCols = array_diff($COUNTY_LAST_COLS, ['mart_last']);

        $allFirsts = array_filter(array_map(fn($c) => $existing[$c] ?? null, $otherFirstCols));
        $allFirsts[] = $martFirst;
        $allFirsts = array_filter($allFirsts);
        $firstSeen = $allFirsts ? min($allFirsts) : $martFirst;

        $allLasts = array_filter(array_map(fn($c) => $existing[$c] ?? null, $otherLastCols));
        $allLasts[] = $martLast;
        $allLasts = array_filter($allLasts);
        $lastSeen = $allLasts ? max($allLasts) : $martLast;

        if ($mode === 'write') {
            $updateStmt->execute([
                ':et' => $g['type'], ':cc' => $countyCount, ':cl' => $countiesList,
                ':mp' => $martParcels, ':mf' => $martFirst, ':ml' => $martLast, ':mv' => $martVolM, ':ma' => $martAvg,
                ':tt' => $totalTxn, ':tv' => $totalVolM, ':oa' => $overallAvg,
                ':fs' => $firstSeen, ':ls' => $lastSeen, ':cn' => $g['canonical'],
            ]);
            $updated++;
        }
    } else {
        if ($mode === 'write') {
            $insertStmt->execute([
                ':cn' => $g['canonical'], ':dn' => $g['display'], ':et' => $g['type'],
                ':cc' => 1, ':cl' => 'Martin',
                ':mp' => $martParcels, ':mf' => $martFirst, ':ml' => $martLast, ':mv' => $martVolM, ':ma' => $martAvg,
                ':tt' => $martParcels, ':tv' => $martVolM, ':oa' => $martAvg,
                ':fs' => $martFirst, ':ls' => $martLast,
            ]);
            $inserted++;
        }
    }

    if ($mode === 'preview' && $previewCount < 10) {
        $status = $existing ? "UPDATE (exists in: {$existing['counties_list']})" : "INSERT (new)";
        echo sprintf(
            "%-40s | parcels=%-4d vol=\$%sM avg=\$%s | %s\n",
            substr($g['display'], 0, 40), $martParcels, $martVolM, number_format($martAvg), $status
        );
        $previewCount++;
    }
}

if ($mode === 'write') {
    $pdo->commit();
    echo "\nDone. Inserted: $inserted | Updated: $updated | Skipped (no valid sale data): $skippedNoSales\n";
} else {
    echo "\nPreview complete (showed up to 10 sample entities, full loop still ran to validate logic).\n";
    echo "Skipped for no valid sale data: $skippedNoSales\n";
    echo "Re-run with --write to persist these changes.\n";
}
