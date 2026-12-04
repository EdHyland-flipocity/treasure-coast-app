<?php $pageTitle = 'St. Lucie County · Market Intelligence'; ?>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title><?= htmlspecialchars($pageTitle) ?></title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,300;0,400;0,600;1,300;1,400&family=Montserrat:wght@300;400;500;600&family=Space+Mono:wght@400;700&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="assets/css/style.css">
</head>
<body>
<div class="app-shell">

    <nav class="topnav">
        <div class="topnav-brand">
            <div class="brand-emblem"></div>
            <div class="brand-text">
                <span class="brand-title">St. Lucie County Market Analysis</span>
                <span class="brand-sub" id="brandSub">Loading transactions &middot; 2009–2025</span>
            </div>
        </div>
        <div class="topnav-meta">
            <div class="live-indicator"><div class="live-dot"></div><span>Live</span></div>
            <div class="topnav-timestamp" id="timestamp">00:00:00</div>
        </div>
    </nav>

    <header class="page-hero">
        <div class="hero-eyebrow">St. Lucie County &middot; Florida &middot; Market Intelligence</div>
        <h1 class="hero-title">Full Market <span>Cycle Intelligence</span></h1>
        <p class="hero-desc">St. Lucie County's real estate market from 2009 onward — pre-2009 county records are unreliable (bulk recoding artifact) and excluded. Price cycle, sub-market breakdown by jurisdiction, parcel vintage, and institutional grantor data no MLS publishes.</p>
        <div class="hero-tags">
            <span class="hero-tag" id="tagTotal">— Transactions</span>
            <span class="hero-tag" id="tagParcels">— Unique Parcels</span>
            <span class="hero-tag">2009–2025</span>
            <span class="hero-tag">Port St. Lucie &middot; Fort Pierce</span>
            <span class="hero-tag">Proprietary Intelligence</span>
        </div>
    </header>

    <div class="filter-panel" style="max-width:420px;margin-bottom:16px;padding:16px;background:var(--bg2,#0B1525);border:1px solid var(--border,#1A2E4A);border-radius:10px;">
        <label class="filter-label" style="font-size:10px;text-transform:uppercase;letter-spacing:0.06em;color:var(--text3,#4A6080);margin-bottom:6px;display:block;">Property Type</label>
        <select class="filter-input" id="landUseFilter" onchange="loadData()" style="width:100%;background:var(--bg3,#0F1E35);border:1px solid var(--border,#1A2E4A);border-radius:6px;color:var(--text,#EDF2F7);padding:9px 10px;font-size:13px;">
            <option value="">All Property Types</option>
            <option value="Single Family">Single Family</option>
            <option value="SingleFam TH">Single Family Townhome</option>
            <option value="Condo">Condo</option>
            <option value="Mobile Homes">Mobile Home</option>
            <option value="Vac Residential">Vacant Residential</option>
            <option value="M-F < 10U">Multi-Family (&lt;10 Units)</option>
        </select>
    </div>

    <div class="kpi-strip">
        <div class="kpi-cell teal">
            <div class="kpi-label">Total Transactions</div>
            <div class="kpi-value" id="kpiTotal">—</div>
            <div class="kpi-sub">2009–2025, cleaned &amp; deduped</div>
        </div>
        <div class="kpi-cell coral">
            <div class="kpi-label">Low → High Spread</div>
            <div class="kpi-value" id="kpiDrop">—</div>
            <div class="kpi-sub" id="kpiDropSub">Low yr vs high yr avg price</div>
        </div>
        <div class="kpi-cell gold">
            <div class="kpi-label">Growth Since Low</div>
            <div class="kpi-value" id="kpiGain">—</div>
            <div class="kpi-sub">Low point → latest avg price</div>
        </div>
        <div class="kpi-cell amber">
            <div class="kpi-label">Latest Avg Sale Price</div>
            <div class="kpi-value" id="kpiAvgLatest">—</div>
            <div class="kpi-sub">Warranty deeds &gt; $10K</div>
        </div>
        <div class="kpi-cell red">
            <div class="kpi-label">Stress Signal (Latest)</div>
            <div class="kpi-value" id="kpiStress">—</div>
            <div class="kpi-sub">Nominal ($100-or-less) transfer share</div>
        </div>
        <div class="kpi-cell violet">
            <div class="kpi-label">Liquidity Compression</div>
            <div class="kpi-value" id="kpiLiq">—</div>
            <div class="kpi-sub">Faster turnover vs 2009-11 baseline</div>
        </div>
    </div>

    <main class="report-main">

        <!-- CHART 1: Price Cycle -->
        <section class="chart-section">
            <div class="chart-header">
                <div class="chart-num">01</div>
                <div class="chart-meta">
                    <div class="chart-title">The Market Cycle — 2009 to 2025</div>
                    <div class="chart-desc">Transaction volume (bars) &amp; average sale price (line), with support &amp; resistance levels derived from the actual price range in the reliable data window.</div>
                </div>
                <div class="chart-insight"><span class="insight-icon">&#9679;</span> Reliable county data begins 2009 — pre-2009 records are ~99% flagged unusable by the county itself</div>
            </div>
            <div class="chart-wrap tall" id="chart1wrap">
                <canvas id="chart1"></canvas>
            </div>
        </section>

        <!-- S/R PANEL -->
        <section class="sr-section">
            <div class="sr-header">
                <div class="chart-meta">
                    <div class="chart-title">Current Technical Position — St. Lucie Avg Sale Price</div>
                    <div class="chart-desc">Derived from the 2009–2025 price structure &middot; not published by any MLS</div>
                </div>
            </div>
            <div class="sr-body" id="srGrid">
                <div class="sr-col">
                    <div class="sr-col-title support">&#9650; Support Levels (Buy Zones)</div>
                    <div id="supportLevels"><!-- populated by JS --></div>
                </div>
                <div class="sr-pivot-col">
                    <div class="pivot-box" id="pivotBox"><!-- populated by JS --></div>
                    <div class="pivot-action">
                        <div class="action-row buy"><span class="action-icon">&#128994;</span><div><div class="action-label">Wholesale Target Entry &#8599;</div><div class="action-val" id="actionBuy">Below S1 — deep value accumulation zone</div></div></div>
                        <div class="action-row hold"><span class="action-icon">&#128993;</span><div><div class="action-label">Hold / Fair Value Zone</div><div class="action-val" id="actionHold">S1 – R1 range</div></div></div>
                        <div class="action-row caution"><span class="action-icon">&#128992;</span><div><div class="action-label">Approaching Resistance</div><div class="action-val" id="actionCaution">R1 – R2 range</div></div></div>
                        <div class="action-row sell"><span class="action-icon">&#128308;</span><div><div class="action-label">Distribution / Take Profit &#8599;</div><div class="action-val" id="actionSell">Above R2 — peak zone</div></div></div>
                    </div>
                </div>
                <div class="sr-col">
                    <div class="sr-col-title resist">&#9660; Resistance Levels (Sell Zones)</div>
                    <div id="resistanceLevels"><!-- populated by JS --></div>
                </div>
            </div>
        </section>

        <!-- CHART 2: Stress Index -->
        <section class="chart-section">
            <div class="chart-header">
                <div class="chart-num">02</div>
                <div class="chart-meta">
                    <div class="chart-title">Market Stress Index</div>
                    <div class="chart-desc">Share of transfers at nominal ($100 or less) price — often family/trust transfers, not necessarily financial distress. Baseline varies by area and ownership demographics.</div>
                </div>
                <div class="chart-insight"><span class="insight-icon">&#9888;</span> <span id="stressInsight">Nominal transfer ratio — monitoring for early warning pattern</span></div>
            </div>
            <div class="chart-wrap" id="chart2wrap">
                <canvas id="chart2"></canvas>
            </div>
            <div class="annotation-grid" id="stressAnnotations"><!-- populated by JS --></div>
        </section>

        <!-- CHART 3: Price Tier Shift -->
        <section class="chart-section">
            <div class="chart-header">
                <div class="chart-num">03</div>
                <div class="chart-meta">
                    <div class="chart-title">Price Tier Distribution Shift — 2009 to 2025</div>
                    <div class="chart-desc">How St. Lucie's price composition changed over the reliable data window — the entry-level market squeeze and the rise of higher tiers.</div>
                </div>
                <div class="chart-insight"><span class="insight-icon">&#9679;</span> Tier bifurcation invisible in a simple median price report</div>
            </div>
            <div class="chart-wrap tall">
                <canvas id="chart4"></canvas>
            </div>
        </section>

        <!-- CHART 4: Jurisdiction -->
        <section class="chart-section">
            <div class="chart-header">
                <div class="chart-num">04</div>
                <div class="chart-meta">
                    <div class="chart-title">Sub-Market Intelligence by Jurisdiction</div>
                    <div class="chart-desc">Transaction volume and average price by municipality — Port St. Lucie, Fort Pierce, St. Lucie Village vs unincorporated county.</div>
                </div>
                <div class="chart-insight"><span class="insight-icon">&#9679;</span> Port St. Lucie dominates volume; smaller jurisdictions may command a pricing premium</div>
            </div>
            <div class="chart-wrap">
                <canvas id="chart5"></canvas>
            </div>
        </section>

        <!-- CHART 5: Building Vintage -->
        <section class="chart-section">
            <div class="chart-header">
                <div class="chart-num">05</div>
                <div class="chart-meta">
                    <div class="chart-title">Housing Stock Vintage Analysis</div>
                    <div class="chart-desc">Age profile of St. Lucie's parcels by construction era, and average square footage per era.</div>
                </div>
                <div class="chart-insight"><span class="insight-icon">&#9679;</span> Rapid post-2000 growth is visible directly in the construction-era breakdown</div>
            </div>
            <div class="chart-wrap">
                <canvas id="chart7"></canvas>
            </div>
        </section>

        <!-- CHART 6: Quarterly -->
        <section class="chart-section">
            <div class="chart-header">
                <div class="chart-num">06</div>
                <div class="chart-meta">
                    <div class="chart-title">Quarterly Transaction Velocity &amp; Price</div>
                    <div class="chart-desc">Quarter-by-quarter view revealing intra-year seasonality and the exact timing of market inflections.</div>
                </div>
                <div class="chart-insight"><span class="insight-icon">&#9679;</span> Seasonality pattern visible across the full data window</div>
            </div>
            <div class="chart-wrap tall">
                <canvas id="chart3"></canvas>
            </div>
        </section>

        <!-- CHART 7: Liquidity -->
        <section class="chart-section">
            <div class="chart-header">
                <div class="chart-num">07</div>
                <div class="chart-meta">
                    <div class="chart-title">The Liquidity Clock</div>
                    <div class="chart-desc">Average days between consecutive warranty deed resales of the same parcel — genuine market velocity data.</div>
                </div>
                <div class="chart-insight" id="liqInsight"><span class="insight-icon">&#9679;</span> 2009-11 baseline vs current — market velocity intelligence</div>
            </div>
            <div class="chart-wrap">
                <canvas id="chartLiq"></canvas>
            </div>
        </section>

        <!-- Top Grantors -->
        <div class="table-section">
            <div class="table-header">
                <div class="table-title">Top Grantor Intelligence</div>
                <div class="table-sub">Most active sellers in St. Lucie County 2009–2025 by warranty deed count — identifies developer/institutional distribution patterns.</div>
            </div>
            <div class="table-wrap" id="grantorTable">
                <div class="loading-row">Loading...</div>
            </div>
        </div>

        <div class="findings-footer">
            <div class="findings-icon">&#9788;</div>
            <div class="findings-text" id="findingsFooterText">Analyzing 2009–2025 market cycle for St. Lucie County...</div>
        </div>

    </main>

    <footer class="app-footer">
        <span class="footer-text">St. Lucie County Market Analysis &middot; Realtime Real Estate Tracker</span>
        <span class="footer-db">rt_realestate &middot; stlucie_transfers_clean &middot; stlucie_resale_pairs &middot; 2009–2025</span>
    </footer>
</div>

<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/chartjs-plugin-annotation@3.0.1/dist/chartjs-plugin-annotation.min.js"></script>
<script src="assets/js/app.js"></script>
</body>
</html>
