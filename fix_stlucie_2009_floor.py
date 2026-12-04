path = "www/stlucie_report/api/data.php"

with open(path, "r") as f:
    content = f.read()

# --- Part 1: shift every date range to start at 2009 (multiple occurrences expected) ---
count_1997 = content.count("BETWEEN 1997 AND 2025")
count_2000 = content.count("BETWEEN 2000 AND 2025")
print(f"Found {count_1997} occurrence(s) of 'BETWEEN 1997 AND 2025'")
print(f"Found {count_2000} occurrence(s) of 'BETWEEN 2000 AND 2025'")

if count_1997 == 0 or count_2000 == 0:
    print("ABORTED - expected occurrences not found, file may already be modified. No changes written.")
    raise SystemExit(1)

content = content.replace("BETWEEN 1997 AND 2025", "BETWEEN 2009 AND 2025")
content = content.replace("BETWEEN 2000 AND 2025", "BETWEEN 2009 AND 2025")

# --- Part 2: replace fixed-year peak/trough detection with dynamic detection ---
old_peaktrough = """    $peak_price   = 0;
    $peak_yr      = 2005;
    foreach ([2004,2005,2006,2007] as $y) {
        if (isset($priceByYear[$y]) && $priceByYear[$y] > $peak_price) {
            $peak_price = $priceByYear[$y]; $peak_yr = $y;
        }
    }
    $trough_price = PHP_INT_MAX;
    $trough_yr    = 2011;
    foreach ([2009,2010,2011,2012,2013] as $y) {
        if (isset($priceByYear[$y]) && $priceByYear[$y] < $trough_price) {
            $trough_price = $priceByYear[$y]; $trough_yr = $y;
        }
    }
    if ($trough_price === PHP_INT_MAX) $trough_price = 150000;"""

new_peaktrough = """    // St. Lucie's reliable transaction data begins in 2009 -- pre-2009 records
    // are ~99% flagged DO NOT USE by the county (a bulk recoding/migration
    // artifact, not genuine disqualification -- see DATA_QUALITY_LESSONS.md).
    // No fixed 2005-boom/2011-crash narrative applies here; peak/trough are
    // derived dynamically from whatever years actually have usable data.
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
    if ($trough_yr === null) $trough_yr = 2009;"""

if content.count(old_peaktrough) != 1:
    print(f"ABORTED - peak/trough block matched {content.count(old_peaktrough)} times, expected 1. No changes written yet (date ranges not saved either).")
    raise SystemExit(1)
content = content.replace(old_peaktrough, new_peaktrough)

# --- Part 3: update support-level labels that assumed the old fixed narrative ---
old_labels = """            ['price'=>round($trough_price,-3), 'label'=>"S4 · {$trough_yr} Absolute Trough — Historic Floor", 'note'=>'Lowest warranty-deed avg price in the cycle — never recovered below this', 'strength'=>'major'],
            ['price'=>round($trough_price*1.3,-3), 'label'=>'S3 · Post-Crash Base 2010–2013', 'note'=>'Multi-year consolidation floor — major structural support zone', 'strength'=>'major'],"""

new_labels = """            ['price'=>round($trough_price,-3), 'label'=>"S4 · {$trough_yr} Low — Floor of Reliable Data (2009+)", 'note'=>'Lowest annual avg price in the usable data window', 'strength'=>'major'],
            ['price'=>round($trough_price*1.3,-3), 'label'=>'S3 · Extended Support Zone', 'note'=>'Structural support derived from the historic floor', 'strength'=>'major'],"""

if content.count(old_labels) != 1:
    print(f"ABORTED - label block matched {content.count(old_labels)} times, expected 1. No changes written yet.")
    raise SystemExit(1)
content = content.replace(old_labels, new_labels)

# All parts matched -- back up and write
import shutil, datetime
shutil.copy(path, f"{path}.bak-{datetime.date.today().isoformat()}-pre2009floor")
with open(path, "w") as f:
    f.write(content)

print("All changes applied successfully:")
print(f"  - {count_1997} + {count_2000} date range(s) shifted to start at 2009")
print("  - Peak/trough detection now dynamic (no fixed 2005/2011 assumption)")
print("  - Support level labels updated to match")
