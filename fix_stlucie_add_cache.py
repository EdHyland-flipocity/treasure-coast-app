path = "www/stlucie_report/api/data.php"

with open(path, "r") as f:
    content = f.read()

old = """<?php
header('Content-Type: application/json');
require_once __DIR__ . '/../includes/db.php';

set_time_limit(120);
ini_set('memory_limit','256M');

try {
    $pdo = getDBConnection();
    $pdo->exec("SET SESSION sql_mode=''");
    $landUse = trim($_GET['land_use'] ?? '');
    $landUseParams = $landUse !== '' ? [':landUse' => $landUse] : [];"""

new = """<?php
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
    $landUseParams = $landUse !== '' ? [':landUse' => $landUse] : [];"""

count = content.count(old)
if count != 1:
    print(f"ABORTED - expected 1 match, found {count}. No changes written.")
else:
    old_echo = """    echo json_encode([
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
    ]);"""
    new_echo = """    $result = json_encode([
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
    echo $result;"""

    count2 = content.count(old_echo)
    if count2 != 1:
        print(f"ABORTED - echo block expected 1 match, found {count2}. No changes written.")
    else:
        import shutil, datetime
        shutil.copy(path, f"{path}.bak-{datetime.date.today().isoformat()}-precache")
        content = content.replace(old, new)
        content = content.replace(old_echo, new_echo)
        with open(path, "w") as f:
            f.write(content)
        print("Cache wrapper added, keyed by land_use filter.")
