<?php
header('Content-Type: application/json');
require_once __DIR__ . '/../includes/db.php';
set_time_limit(30);

$mode      = trim($_GET['mode'] ?? '');
$parcelId  = trim($_GET['parcel_id'] ?? '');
$buyerName = trim($_GET['buyer'] ?? '');

try {
    $pdo = getDBConnection();
    $pdo->exec("SET SESSION sql_mode=''");

    if ($mode === 'parcel' && $parcelId !== '') {
        $stmt = $pdo->prepare("
            SELECT p.*, ps.YearBuilt, ps.BuildingTypeDescription, ps.Beds, ps.Baths, ps.TotalFinishedArea,
                pv.JustMarketValue, pv.TotalTaxableValue
            FROM martin_parcels p
            LEFT JOIN martin_parcel_structure ps ON ps.PropertyID = p.PropertyID
            LEFT JOIN martin_parcel_values pv ON pv.PropertyID = p.PropertyID
            WHERE p.ParcelID = :pid
        ");
        $stmt->execute([':pid' => $parcelId]);
        $parcel = $stmt->fetch();
        if (!$parcel) {
            echo json_encode(['success' => false, 'error' => 'Parcel not found.']);
            exit;
        }
        echo json_encode(['success' => true, 'mode' => 'parcel', 'parcel' => $parcel]);
        exit;
    }

    if ($mode === 'buyer' && $buyerName !== '') {
        // Mailing address - tied to the specific parcel this buyer purchased in this flip
        $mailing = null;
        if ($parcelId !== '') {
            $stmt = $pdo->prepare("
                SELECT pm.Owner1, pm.MailAddress, pm.MailAddress2, pm.MailCity, pm.MailState, pm.MailZip, pm.MailCountry
                FROM martin_parcels p
                JOIN martin_parcel_mailing pm ON pm.PropertyID = p.PropertyID
                WHERE p.ParcelID = :pid
            ");
            $stmt->execute([':pid' => $parcelId]);
            $mailing = $stmt->fetch() ?: null;
        }

        // Full flip track record for this buyer name across all their flips
        $stmt = $pdo->prepare("
            SELECT COUNT(*) AS flip_count,
                ROUND(AVG(gain_pct), 1) AS avg_gain_pct,
                ROUND(SUM(dollar_gain), 0) AS total_gain,
                ROUND(AVG(hold_days)) AS avg_hold_days
            FROM martin_flip_pairs WHERE buyer = :buyer
        ");
        $stmt->execute([':buyer' => $buyerName]);
        $summary = $stmt->fetch();

        $stmt = $pdo->prepare("
            SELECT ParcelID, seller, buy_date, sell_date, buy_price, sell_price, dollar_gain, gain_pct, hold_days
            FROM martin_flip_pairs WHERE buyer = :buyer
            ORDER BY sell_date DESC LIMIT 10
        ");
        $stmt->execute([':buyer' => $buyerName]);
        $flips = $stmt->fetchAll();

        echo json_encode([
            'success' => true, 'mode' => 'buyer',
            'buyer' => $buyerName, 'mailing' => $mailing,
            'summary' => $summary, 'flips' => $flips,
        ]);
        exit;
    }

    echo json_encode(['success' => false, 'error' => 'Invalid mode or missing parameters.']);

} catch (PDOException $e) {
    http_response_code(500);
    echo json_encode(['success' => false, 'error' => $e->getMessage()]);
}
