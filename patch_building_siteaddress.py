import sys

path = "www/condo_dashboard/api/data.php"

with open(path, "r") as f:
    content = f.read()

replacements = []

# --- Replacement 1: St. Lucie building block ---
old1 = """        if ($county === 'St. Lucie') {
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

            $stmt = $pdo->prepare("
                SELECT
                    COUNT(DISTINCT p.PropertyID) as total_units,
                    COUNT(DISTINCT CASE WHEN e.Exemption IN ('0500','0509','0550','0565','0600','0700','0750','0800') THEN p.PropertyID END) as homestead_units
                FROM stlucie_parcels p
                LEFT JOIN stlucie_exemptions e ON e.PropertyID = p.PropertyID
                WHERE p.SubdivisionName = :name AND p.LandUse = '0400'
            ");
            $stmt->execute([':name' => $name]);
            $occupancy = $stmt->fetch();

            $stmt = $pdo->prepare("
                SELECT
                    COUNT(DISTINCT p.PropertyID) as total_units,
                    COUNT(DISTINCT CASE WHEN o.StateProvince IS NOT NULL AND o.StateProvince != '' AND o.StateProvince != 'FL' THEN p.PropertyID END) as out_of_state_units
                FROM stlucie_parcels p
                LEFT JOIN stlucie_owners o ON o.PropertyID = p.PropertyID AND o.IsPrimaryFlag = 'True'
                WHERE p.SubdivisionName = :name AND p.LandUse = '0400'
            ");
            $stmt->execute([':name' => $name]);
            $absentee = $stmt->fetch();

            $stmt = $pdo->prepare("
                SELECT YEAR(t.SaleDate) as yr,
                    COUNT(*) as sales,
                    ROUND(AVG(CASE WHEN t.NALCodeDescription LIKE 'Qual%' THEN t.SalePrice END), 0) as avg_price,
                    SUM(CASE WHEN t.NALCodeDescription LIKE 'Dis%' OR t.NALCodeDescription LIKE 'D2%' THEN 1 ELSE 0 END) as nominal_transfers
                FROM stlucie_transfers t
                JOIN stlucie_parcels p ON p.PropertyID = t.PropertyID
                WHERE p.SubdivisionName = :name AND p.LandUse = '0400'
                AND t.SaleDate IS NOT NULL AND t.NALCodeDescription NOT LIKE '%DO NOT USE%'
                AND YEAR(t.SaleDate) BETWEEN 2015 AND 2025
                GROUP BY YEAR(t.SaleDate)
                ORDER BY yr
            ");
            $stmt->execute([':name' => $name]);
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
                WHERE p.SubdivisionName = :name AND p.LandUse = '0400'
                ORDER BY sl.UnitNumber
                LIMIT 100
            ");
            $stmt->execute([':name' => $name]);
            $roster = $stmt->fetchAll();

        } else {"""

new1 = """        if ($county === 'St. Lucie') {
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

        } else {"""

replacements.append(("St. Lucie building block", old1, new1))

# --- Replacement 2: Martin building block ---
old2 = """        } else {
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
            $stmt = $pdo->prepare("
                SELECT
                    COUNT(DISTINCT p.PropertyID) as total_units,
                    COUNT(DISTINCT e.PropertyID) as homestead_units
                FROM martin_parcels p
                LEFT JOIN martin_exemptions e
                    ON e.PropertyID = p.PropertyID
                    AND e.Exemption = '01'
                    AND e.YearID = (SELECT MAX(YearID) FROM martin_exemptions)
                WHERE p.SubdivisionDescription = :name AND p.LandUseCode = '0400'
            ");
            $stmt->execute([':name' => $name]);
            $occupancy = $stmt->fetch();
            $stmt = $pdo->prepare("
                SELECT
                    COUNT(DISTINCT p.PropertyID) as total_units,
                    COUNT(DISTINCT CASE WHEN pm.MailState IS NOT NULL AND pm.MailState != 'FL' THEN p.PropertyID END) as out_of_state_units
                FROM martin_parcels p
                LEFT JOIN martin_parcel_mailing pm ON pm.PropertyID = p.PropertyID
                WHERE p.SubdivisionDescription = :name AND p.LandUseCode = '0400'
            ");
            $stmt->execute([':name' => $name]);
            $absentee = $stmt->fetch();
            $stmt = $pdo->prepare("
                SELECT YEAR(t.SaleDate) as yr,
                    COUNT(*) as sales,
                    ROUND(AVG(CASE WHEN t.SalePrice > 100 THEN t.SalePrice END), 0) as avg_price,
                    SUM(CASE WHEN t.SalePrice <= 100 THEN 1 ELSE 0 END) as nominal_transfers
                FROM martin_transfers t
                JOIN martin_parcels p ON p.PropertyID = t.PropertyID
                WHERE p.SubdivisionDescription = :name AND p.LandUseCode = '0400'
                AND t.SaleDate IS NOT NULL AND YEAR(t.SaleDate) BETWEEN 2015 AND 2025
                GROUP BY YEAR(t.SaleDate)
                ORDER BY yr
            ");
            $stmt->execute([':name' => $name]);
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
                WHERE p.SubdivisionDescription = :name AND p.LandUseCode = '0400'
                ORDER BY p.CondoUnit
                LIMIT 100
            ");
            $stmt->execute([':name' => $name]);
            $roster = $stmt->fetchAll();
        }"""

new2 = """        } else {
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
        }"""

replacements.append(("Martin building block", old2, new2))

# --- Replacement 3: ownStmt (warrantability) block ---
old3 = """        if ($county === 'St. Lucie') {
            $ownStmt = $pdo->prepare("
                SELECT o.OwnerFirstName, o.OwnerLastName, o.Street1 as MailAddress
                FROM stlucie_parcels p
                JOIN stlucie_owners o ON o.PropertyID = p.PropertyID AND o.IsPrimaryFlag = 'True'
                WHERE p.SubdivisionName = :name AND p.LandUse = '0400'
            ");
        } else {
            $ownStmt = $pdo->prepare("
                SELECT o.OwnerFirstName, o.OwnerLastName, pm.MailAddress
                FROM martin_parcels p
                JOIN martin_owners o ON o.PropertyID = p.PropertyID AND o.IsPrimaryFlag = '1'
                LEFT JOIN martin_parcel_mailing pm ON pm.PropertyID = p.PropertyID
                WHERE p.SubdivisionDescription = :name AND p.LandUseCode = '0400'
            ");
        }
        $ownStmt->execute([':name' => $name]);"""

new3 = """        if ($county === 'St. Lucie') {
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
        $ownStmt->execute([':name' => $name, ':addr' => $addr]);"""

replacements.append(("Owner/warrantability block", old3, new3))

# --- Verify every old block appears exactly once before touching anything ---
errors = []
for label, old, new in replacements:
    count = content.count(old)
    if count != 1:
        errors.append(f"  [{label}] expected 1 match, found {count}")

if errors:
    print("ABORTED - no changes written. Problems found:")
    for e in errors:
        print(e)
    print("\nPaste this output back so the exact mismatch can be diagnosed.")
    sys.exit(1)

# --- All good: back up, then apply all three replacements ---
import shutil, datetime
backup_path = f"{path}.bak-{datetime.date.today().isoformat()}-patch"
shutil.copy(path, backup_path)
print(f"Backup written to {backup_path}")

for label, old, new in replacements:
    content = content.replace(old, new)
    print(f"Applied: {label}")

with open(path, "w") as f:
    f.write(content)

print("\nAll 3 replacements applied successfully.")
