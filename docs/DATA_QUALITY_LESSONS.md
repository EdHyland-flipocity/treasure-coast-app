# Data Quality Lessons Log

Read this before building any new feature that touches raw county data, aggregate statistics, or any externally-sourced rule (compliance, regulatory, or industry-standard). Every entry here cost real debugging time or, in one case, went out in real communications before being caught. Don't repeat them.

## 1. Never trust a single search result for a compliance/regulatory number
Built the single-entity concentration check on one search result stating a 10% threshold. That was Fannie Mae's *pre-2018* rule — the actual current rule is 20% for large projects, and the small-project tier is a unit count, not a percentage at all. This went out in real outreach emails before being caught by a follow-up question. **Rule:** any regulatory number gets logged in `COMPLIANCE_RULES.md` with 2+ cross-checked, dated sources before it's implemented — see that file's process section.

## 2. `COUNT(DISTINCT col1, col2, ...)` (multi-column) is unreliable in MySQL
Produces false results when any column is NULL. Confirmed wrong on Indian River (NULL columns), Martin owners (NULL first names), and gave two different wrong numbers on `martin_transfers` even with `COALESCE`. **Always use `GROUP BY` + count-the-groups instead.**

## 3. Verify file changes landed before debugging behavior
Multiple sessions lost time debugging "broken" code that was actually just a stale or wrong file. **Always `grep -n` for a known unique string + check `ls -la` timestamp before assuming the code itself is wrong.** This is why later sessions moved to extracting exact text directly from the live file (`sed -n`) before building any patch, rather than reconstructing from a chat paste — chat-copied text can silently differ in whitespace from what's actually on disk.

## 4. Sentinel/placeholder values hide in date and price fields
`1901-01-01` in `martin_transfers.SaleDate` = "no real date," not an antique transaction (37,388 occurrences). `SalePrice <= 100` in Martin = likely nominal/non-arm's-length. **Always check the actual distribution of a date/price column for suspicious repeated values before trusting it — don't assume a populated field is a real value.**

## 5. Explicit "DO NOT USE" qualification codes exist — use them
St. Lucie's `NALCodeDescription` explicitly flags disqualified sales ("Disq Sale DO NOT USE," "TEMP-REMOVE DO NOT USE," etc.) — over 500,000 of ~953,000 transfer rows. Always check for a qualification/NAL code field before assuming raw price or date filtering is sufficient to identify real transactions.

## 6. GROUP BY granularity can silently fragment or wrongly merge data
St. Lucie's `SiteAddress` includes the unit number, so grouping by it fragmented a 256-unit building into 256 single-unit groups (none passed a `HAVING count >= 5` filter). Conversely, grouping individuals by name alone (without mailing address) risks merging two different people who share a name. **Always sanity-check what a GROUP BY key actually uniquely identifies, especially across counties with different data conventions — the same field name can mean something different.**

## 7. Boolean/flag fields use different conventions across data sources
Martin's `IsPrimaryFlag` uses `'1'`. St. Lucie's uses the string `'True'`. Assuming a shared convention across counties silently breaks joins (returns 0 rows) rather than erroring. **Check actual distinct values of any flag/type field per data source — never assume convention transfers between sources.**

## 8. MySQL collation mismatches break UNION/JOIN across tables from different eras
`martin_parcels` (created under MySQL 8's `utf8mb4_0900_ai_ci` default) vs. `stlucie_*` tables (created as `utf8mb4_unicode_ci`) caused a UNION to fail outright. **When combining tables created at different times, check `information_schema.COLUMNS` for collation before writing cross-table queries.**

## 9. `canonical_name` uniqueness in `entity_intelligence` requires careful key design
Organizations/trusts can be matched by name alone safely (LLC names are effectively unique). Individuals cannot — two different "JOHN SMITH"s must not collide. **Individual canonical keys must include a disambiguator (mailing address), accepting that this undercounts people who moved/changed address rather than risk wrongly merging two different people.**

## 10. `local_infile` and file-copy tooling need explicit verification, not assumption
`LOAD DATA LOCAL INFILE` failed silently as a permissions issue (`local_infile = OFF`) requiring a config file change + service restart, not just a client flag. Encoding mismatches (Windows-1252 vs UTF-8) in source CSVs threw hard errors that needed `CHARACTER SET latin1` on the load, not a client-side fix.

## 11. Full-table-scans hide inside seemingly small per-entity loops
A population script that looked fine in small-scale testing took over an hour because a `WHERE UPPER(TRIM(CONCAT(...)))` clause prevented index use, forcing a full 152K-row scan per entity, x2,288 entities. **`GROUP_CONCAT` to gather everything in the original aggregate query (already proven fast) beats re-querying per entity — watch for any pattern that loops a per-row query across a large result set.**

## 12. Placeholder owner names get grouped as fake "bulk owners"
St. Lucie's owner data uses "RESIDENT" as a placeholder (1,519 occurrences) when the actual owner-of-record couldn't be resolved. The blank-first-name-means-entity heuristic (see lesson on entity resolution) grouped all of these together, making "RESIDENT" appear as a top owner in live concentration checks — caught via a user-reported `[RESIDENT]` warrantability banner. **Same fix as the Martin `CONDOMINIUM HEADER`/`PROPERTY OWNER` junk exclusion: an exact-match exclusion list, not a wildcard** (a broad `%RESIDENT%` search would have wrongly excluded real entities like "residential trusts" and HOA "residential community associations"). Any new owner-grouping logic needs this same exclusion list applied — currently implemented in the `building` mode concentration check; `owner_portfolio` mode should get it too if/when it's extended beyond Martin.

## 13. When porting a script to a new data source, re-verify EVERY filter, not just the obviously-different ones
Porting Martin's buyer-scoring script to St. Lucie, I adapted the big structural differences (no Grantee, different homestead codes, different deed codes) but missed porting a small, easy-to-overlook filter: Martin's original query has `AND t.SalePrice > 50000` to exclude nominal/non-market transfers from buyer profiles. Without it, entities that acquired properties via $100 nominal transfers (affiliate/related-party restructuring, not real purchases) showed up as "active buyers" with a meaningless average price. Caught via eyeballing the dry-run sample output before writing — reinforces why every population script must show a real, human-reviewed sample before the actual write, not just a row count.

## 14. Multi-building condo complexes share one SubdivisionDescription/SubdivisionName
A single named complex (e.g. "THE SANDPEBBLE CONDO") can span multiple physical
buildings at different SiteAddress values, all sharing one SubdivisionDescription.
Any query scoped to "one building" must filter by SiteAddress too, not just the
subdivision name — otherwise it silently aggregates units, owners, and KPIs across
every building in the complex. Symptom: a roster showing far more units than the
building actually has, with the same unit number repeated under different owners.
Also watch for a junk placeholder value: SiteAddress = '0 UNASSIGNED'.

## 15. St. Lucie sentinel price: $10,990,000 (2009, NAL='D2-Administr')
Exactly 440 rows in stlucie_transfers carry the identical price $10,990,000, all
in 2009, all tagged NALCodeDescription='D2-Administr', all LandUse='0000' (Vacant
Residential). This is a placeholder/artifact value from a bulk administrative
correction, not real sale data — it does not carry the "DO NOT USE" flag, so it
survives the standard DO-NOT-USE filter and silently wrecks any average-price
calculation for 2009 unless explicitly excluded:
  NOT (SalePrice = 10990000 AND NALCodeDescription = 'D2-Administr')
Symptom: one year's avg_price wildly out of line with neighboring years (e.g.
$1.04M average against a true median of $108K).

## 16. St. Lucie "Qual 2+ ids" bulk multi-parcel sales duplicate price across parcels
NAL code "Qual 2+ ids" marks a sale covering multiple parcels — but the raw data
stamps the FULL bundle price on every individual parcel's transfer record, not an
allocated per-parcel price. This affects ~12-15% of transactions in every year,
not just one. A bulk deal covering e.g. 700 lots looks like 700 separate full-
priced sales unless deduplicated. Fix: collapse to one representative row per
(SalePrice, SaleDate, Grantor) combination before counting/averaging. This is now
baked into stlucie_transfers_clean (see lesson #17) rather than handled per-query.

## 17. St. Lucie reliable transaction data begins in 2009
Pre-2009 records in stlucie_transfers are ~99% flagged "DO NOT USE" by the county
(e.g. 1997: 16,183 of 16,190 rows; 2003: 36,930 of 36,943) — almost certainly a
bulk recoding/system migration event around 2009, not genuine mass disqualification.
Whatever survives the filter for pre-2009 years is a tiny, non-representative
sample (as low as 6-18 transactions/year countywide) that produces wild, meaningless
percentages (e.g. 100% "nominal transfer" years). Unlike Martin, which has usable
data back to 1997, St. Lucie's county-wide reports (price cycle, stress index,
tier shift, peak/trough detection) should restrict to 2009+ and treat pre-2009 as
unusable, not just noisy.

## Performance note: stlucie_transfers_clean and stlucie_resale_pairs
Applying lessons #15/#16 live via a derived subquery on every request cost ~31s
per report load. Per the project's established pre-computed-table pattern (see
martin_flip_pairs), this is now materialized once into stlucie_transfers_clean
(filtered + deduped, indexed on PropertyID/SaleDate/Grantor/SalePrice/DeedDescription)
and stlucie_resale_pairs (pre-computed hold-time pairs, avoiding a live self-join
that alone cost 12.8s). Re-run both population scripts if stlucie_transfers is
ever re-imported from a fresh CAMA pull.
