# Treasure Coast Intelligence Platform — Session Journal
**Date:** August 2026 (continuation of prior journal — St. Lucie sentinel/dedup work, front-end rebuild, and Telegram bot build)
**App location:** `~/treasure-coast-app`
**Telegram bot location:** `~/treasure-coast-app/telegram_bot`
**DB:** `rt_realestate` on `127.0.0.1:3306`, user `crypto`

---

## IMMEDIATE NEXT TASKS (pick up here)

1. **Run one real completed Telegram Stars payment** (`/supporter` or `/founding`) to verify the `pre_checkout_query` → `successful_payment` → DB write → tier upgrade loop. Everything up to the payment sheet has been tested; the actual completion webhook has not fired yet.
2. **Condo Dashboard — remaining pieces, in priority order Ed gave:**
   - Motivated Seller Radar + Condo Matchmaker (interactive signals) — not yet ported to the bot
   - Owner Portfolio + New Owner Alerts — not yet ported to the bot
3. **Indian River County market report** — not started. Uses a *different* schema than Martin/St. Lucie (`indian_river_sales`, `indian_river_owners`, `indian_river_flip_pairs` — a sales/owner/flip-pair browser, not the yearly-aggregate market-cycle style). Will need its own investigation, similar depth to what Flip Velocity Tracker required.
4. **Port St. Lucie / Jensen Beach city-level market reports** — originally requested, not yet started (got sidetracked into St. Lucie's Market Intelligence rebuild + the whole Telegram bot build). Decision point still open: county-wide-with-filter (Martin style) vs city-specific.
5. **Log rotation** — `bot_debug.log`, `bot_service.log`, `monthly_report.log`, `channel_teaser.log` all grow unbounded, none rotated yet.
6. **Crash/error alerting** — no mechanism yet for Ed to find out if `flipocity-analytics-bot.service` goes down other than checking manually.
7. **GitHub push + laptop install** — original ask from early this session, never reached. Everything built this session (data.php rewrite, front-end rebuild, whole telegram_bot/ directory) is uncommitted.

---

## What was accomplished this session (chronological)

### 1. St. Lucie Market Report — full data-layer rebuild
Old `stlucie_report/api/data.php` was querying a stale, separate table (`stluciecty_singleFamily`) never connected to the CAMA rebuild done earlier. Rebuilt from scratch mirroring `martin_report/api/data.php`'s structure (price cycle, quarterly, stress index, tier shift, jurisdictions, building vintage, liquidity, top grantors, S/R levels, findings), scoped county-wide with an optional property type filter (`LandUseDescription`), matching Martin's pattern rather than staying Single-Family-only.

**Three genuine data-quality bugs found and fixed** (now logged in `docs/DATA_QUALITY_LESSONS.md` as lessons #14-17):
- **Lesson #14** (retroactively documented, from earlier Sandpebble fix): multi-building condo complexes share one `SubdivisionDescription`/`SubdivisionName` across distinct `SiteAddress` values — any building-scoped query must filter by `SiteAddress` too.
- **Lesson #15**: a `$10,990,000` sentinel/placeholder price — 440 rows, all 2009, all `NAL='D2-Administr'`, `LandUse='0000'`. Excluded via `NOT (SalePrice = 10990000 AND NALCodeDescription = 'D2-Administr')`.
- **Lesson #16**: `NAL='Qual 2+ ids'` bulk multi-parcel sales stamp the *full bundle price* on every individual parcel in the deal (~12-15% of transactions every year). Fixed by deduplicating to one representative row per (SalePrice, SaleDate, Grantor).
- **Lesson #17**: St. Lucie's reliable transaction data begins **2009** — pre-2009 records are ~99% flagged `DO NOT USE` (a bulk county recoding artifact, not genuine mass disqualification). Reports restricted to 2009-2025; peak/trough S/R detection made dynamic (no fixed 2005/2011 assumption) rather than assuming Martin's boom-bust shape applies.

**Performance**: applying the sentinel/dedup fixes live cost ~31s/request. Materialized into `stlucie_transfers_clean` (indexed on PropertyID/SaleDate/Grantor/SalePrice/DeedDescription) and `stlucie_resale_pairs` (pre-computed hold-time pairs — the live self-join alone cost 12.8s). Final response time: ~7s cold, ~6ms cached. Filter-aware file cache added (keyed by `land_use` param, 24h TTL).

### 2. St. Lucie front-end rebuild
Old `stlucie_report/index.php` still rendered the bedroom/sqft-style report. Rebuilt using **St. Lucie's own established CSS vocabulary** (`.chart-header`/`.chart-num`/`.chart-insight`, `.sr-section`/`.sr-body`, teal accent) rather than copying Martin's class names — confirmed via CSS diff that St. Lucie's stylesheet already anticipated a 6-cell KPI strip (CRA History, Martin-only, correctly excluded). New `app.js` mirrors Martin's chart-building functions, adapted for the new data shape. Two real front-end bugs found and fixed:
- Missing `.annotation-grid` CSS (never existed in St. Lucie's stylesheet) — added.
- Charts didn't redraw on filter change — Chart.js silently no-ops calling `new Chart()` on a canvas that already has an instance. Fixed by adding `Chart.getChart(ctx)?.destroy()` before each redraw, across all 7 chart functions.
- Y-axis formatter hardcoded `/1000 + 'K'` even for small filtered datasets, showing "0K" — made adaptive (`v >= 1000 ? K-format : plain number`).

### 3. Telegram bot — full build, Phases 0-5 (Python, `python-telegram-bot`, pymysql, matplotlib, systemd)
Bot: **@FlipocityAnalyticsBot**. Public channel: **@FlipocityAnalytics**.

- **Phase 0**: bot skeleton, token handling via `.env` + `python-dotenv`, `/start`.
- **Phase 1**: live DB → matplotlib chart → Telegram photo pipeline (`/stlucie`), dark-theme styled to match the web dashboard.
- **Phase 2**: interactive property-type filter via inline keyboard buttons, editing the message in place (`Chart.getChart`-equivalent fix needed here too — `python-telegram-bot` doesn't auto-destroy, but `edit_message_media` handles it correctly since it's a different API path).
- **Phase 3**: subscriber tiers (`telegram_subscribers` table: free/supporter/founding), Telegram **Stars** payments — Supporter $10/mo (750 Stars, **recurring**, built via `create_invoice_link()` + `subscription_period=2592000`, NOT `send_invoice()` which doesn't support recurring at all — real `python-telegram-bot` API gap discovered via a live `TypeError`), Founding $25 one-time (1900 Stars, `send_invoice()` direct). Full tier gating: free = last 3 years + 2 filters, Supporter/Founding = full history + all filters + 6 premium report sections (`/stress`, `/tiershift`, `/jurisdictions`, `/vintage`, `/liquidity`, `/grantors`) + `/fullreport`.
- **Phase 4**: monthly automated report push to paid subscribers via systemd timer (`flipocity-monthly-report.timer`, 1st of month 9am).
- **Phase 5**: public teaser channel with monthly auto-post (`flipocity-channel-teaser.timer`, 10am) — required switching the channel from **private** to **public** (Bot API can't resolve `@username` on a private channel even if the display name shows one; the invite-link format `t.me/+xxxxx` is the tell). Admin override via `ADMIN_TELEGRAM_USER_IDS` env var + `/whoami` command.
- **Martin County full suite**: `/martin` + filter (10 property types), `/martinstress`, `/martintiershift`, `/martinjurisdictions`, `/martincra` (CRA District History — Martin-only, no St. Lucie equivalent), `/martinvintage`, `/martinliquidity`, `/martingrantors`, `/martinfullreport`. Uses existing `martin_parcel_structure` (vintage) and `martin_flip_pairs` (liquidity, confirmed comprehensive — real losses, 1-4109 day hold range, not filtered to short-term flips) directly, no new tables needed.
- **Flip Velocity Tracker**: `/flipvelocity` (3-panel: gain distribution, hold-time distribution, flips-per-year), `/topflippers` (leaderboard), `/flipbuyer <name>` (fuzzy search with disambiguation list, mirrors `treasure_fliptracker/api/detail.php`'s buyer mode).
- **Condo Dashboard core lookup**: `/condo`, `/condomartin`, `/condostlucie` — search returns tappable inline buttons (building name + address + unit count) when multiple matches, direct chart+caption when one match. Ported the full owner-grouping heuristic (blank-first-name = entity, exclusion list, mailing-address grouping) and the corrected Fannie Mae warrantability threshold (20% for 21+ units, 2-unit cap for 5-20 units) faithfully from `condo_dashboard/api/data.php`. Validated against Sandpebble's known building-by-building numbers from earlier this session. Chart output: two-panel (Price & Sales Activity + Market Stress Index), matching the web app's visual layout per Ed's explicit request for consistency.

---

## Standing lessons from this session (new, add to DATA_QUALITY_LESSONS.md if not already there)

- **`load_dotenv()` doesn't override existing shell environment variables by default** — a stale exported var can silently shadow a `.env` file's value. Always use `load_dotenv(override=True)` for project-scoped config.
- **`lambda u,c: some_async_fn(u,c,arg)` inside `CommandHandler` silently fails** — `python-telegram-bot` needs a real `async def` wrapper; a lambda returns an unexecuted coroutine that's never awaited, with zero error output. If a command produces total silence (not even an error), check for this first.
- **`Chart.js` (web) silently no-ops** creating a second chart on a canvas that already has one — must `Chart.getChart(ctx)?.destroy()` before redrawing.
- **MySQL `Decimal` (via pymysql) can't be multiplied by a plain Python `float` literal** — `TypeError: unsupported operand type(s) for *`. Cast explicitly: `float(row['col'] or 0) * 100.0`.
- **Telegram Stars recurring subscriptions require `create_invoice_link()`, not `send_invoice()`** — the latter's Bot API method genuinely doesn't accept `subscription_period` at all (confirmed via TypeError, not assumption). One-time payments use `send_invoice()` directly; recurring ones must build a link and present it as a button.
- **A systemd `Restart=always` service can still race a leftover manually-started process** if you don't `pkill` the manual one before enabling the service — caused a multi-hour 409 Conflict debugging detour where a stale process from a *previous day* silently won the polling race against every freshly-started instance since. Always verify `ps aux | grep bot.py` shows exactly one PID, with a timestamp matching your most recent restart, before trusting any "it's not working" diagnosis.
- **A Telegram channel can display a public-looking `@username` in its header while actually being private** (invite-link based) — only resolvable-by-bots if explicitly set to Public via Channel Settings → Channel Type. Check the actual `t.me/...` link format (`t.me/ChannelName` = public, `t.me/+xxxxx` = private) if `get_chat`/`send_message` fail with "Chat not found" despite everything else looking correct.
- **Large multi-line `str.replace()` patches are fragile at scale** — several patches this session silently failed (0 matches) due to whitespace/formatting drift between what was assumed and actual file content, even when copy-pasting real output. When a big block match fails repeatedly, anchor on the smallest unique single-line string instead (e.g. `def main():`) and insert relative to that.

---

## Reference: what's running right now

- `flipocity-analytics-bot.service` — main bot, `Restart=always`
- `flipocity-monthly-report.timer` — 1st of month, 9:00 AM
- `flipocity-channel-teaser.timer` — 1st of month, 10:00 AM
- `flipocity-crypto-bot.service` — **unrelated older bot** (crypto-pattern-app), different token, do not confuse with the above
