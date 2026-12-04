<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>Condo Building Dashboard</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,300;0,400;0,600;1,300;1,400&family=Montserrat:wght@300;400;500;600&family=Space+Mono:wght@400;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="assets/css/style.css">
</head>
<body>

<div class="top-bar">
  <div class="header">
    <div class="header-emblem">CB</div>
    <div class="header-text">
      <div class="header-title">Condo Building Dashboard</div>
      <div class="header-sub">Building-level intelligence for property managers &amp; HOA boards</div>
    </div>
  </div>
  <div class="top-bar-actions">
    <div class="scroll-sync-indicator" id="scrollSyncIndicator" style="display:none">🔗 Scroll Synced <span class="kbd">Ctrl+Shift+L</span></div>
    <button class="split-toggle-btn" id="splitToggleBtn" title="Compare two buildings side by side (Ctrl+Shift+D)">
      <span id="splitBtnIcon">⊞</span> <span id="splitBtnLabel">Compare Buildings</span>
    </button>
  </div>
</div>

<div class="compare-container" id="compareContainer">

  <!-- PANEL A -->
  <div class="panel" id="panel-a" data-panel="a">
    <div class="panel-scroll" id="scroll-a">
      <div class="app-shell">

        <div class="hero" id="hero-a">
          <div class="hero-eyebrow">MARTIN COUNTY · BUILDING-LEVEL VIEW</div>
          <h1 class="hero-title">Look Up <span>Your Building</span></h1>
          <div class="hero-desc">Search any condo building or complex to see real ownership mix, absentee rates, price history, and a full unit roster.</div>
        </div>

        <div class="search-panel">
          <label class="filter-label">Search Building Name</label>
          <div class="search-row">
            <input type="text" id="buildingSearch-a" class="filter-input" placeholder="e.g. Cedar Pointe, Vista Pines..." autocomplete="off">
          </div>
          <div id="searchResults-a" class="search-results"></div>
        </div>

        <div id="dashboardArea-a" style="display:none">
          <div class="building-header">
            <div class="building-name" id="bldgName-a">—</div>
            <div class="building-address" id="bldgAddress-a">—</div>
          </div>

          <div class="kpi-strip">
            <div class="kpi-card"><div class="kpi-label">Total Units</div><div class="kpi-val teal" id="kpiUnits-a">—</div></div>
            <div class="kpi-card"><div class="kpi-label">Owner-Occupied</div><div class="kpi-val green" id="kpiOccupied-a">—</div></div>
            <div class="kpi-card"><div class="kpi-label">Investor / Non-Homestead</div><div class="kpi-val gold" id="kpiInvestor-a">—</div></div>
            <div class="kpi-card"><div class="kpi-label">Out-of-State Owners</div><div class="kpi-val violet" id="kpiOOS-a">—</div></div>
            <div class="kpi-card"><div class="kpi-label">Latest Avg Price</div><div class="kpi-val teal" id="kpiPrice-a">—</div></div>
            <div class="kpi-card"><div class="kpi-label">5-Yr Price Change</div><div class="kpi-val red" id="kpiTrend-a">—</div></div>
          </div>
          <div class="concentration-banner" id="concBanner-a"></div>

          <div class="table-section new-owners-section">
            <div class="table-header new-owners-header">
              <div>
                <div class="table-title">🔔 New Owner Alerts</div>
                <div class="table-sub" id="newOwnersSub-a">Recent sales — new owners to onboard</div>
              </div>
              <select class="days-select" id="newOwnersDays-a">
                <option value="30">Last 30 days</option>
                <option value="90" selected>Last 90 days</option>
                <option value="180">Last 6 months</option>
              </select>
            </div>
            <div class="table-wrap">
              <table>
                <thead><tr><th>Unit</th><th>New Owner</th><th>Sale Date</th><th>Sale Price</th><th>Mailing City/State</th></tr></thead>
                <tbody id="newOwnersBody-a"></tbody>
              </table>
            </div>
          </div>

          <div class="chart-section">
            <div class="chart-title">Price &amp; Sales Activity — 2015 to 2025</div>
            <div class="chart-sub">Average sale price and transaction volume within this building over time</div>
            <div class="chart-wrap"><canvas id="priceChart-a"></canvas></div>
          </div>

          <div class="chart-section">
            <div class="chart-title">Market Stress Index</div>
            <div class="chart-sub">Share of transfers at nominal ($100 or less) price — often family/trust transfers in older buildings, not necessarily financial distress. Baseline varies by building age and ownership demographics.</div>
            <div class="chart-wrap"><canvas id="stressChart-a"></canvas></div>
          </div>

	  <div class="table-section">
  <div class="tab-nav">
    <button class="tab-btn active" data-tab="radar" onclick="switchTab('a','radar')">📡 Motivated Seller Radar</button>
    <button class="tab-btn" data-tab="matchmaker" onclick="switchTab('a','matchmaker')">🤝 Condo Matchmaker</button>
  </div>

  <div class="tab-panel active" id="tab-radar-a">
    <div class="table-header">
      <div class="table-sub" id="radarSub-a">Owners in this building scored likely to sell</div>
    </div>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Unit</th><th>Owner</th><th>Score</th><th>Purchase Price</th><th>Premium Paid</th><th>Hold</th><th>Signals</th></tr></thead>
        <tbody id="radarBody-a"></tbody>
      </table>
    </div>
  </div>

  <div class="tab-panel" id="tab-matchmaker-a">
    <div class="table-header">
      <div class="table-sub" id="matchmakerSub-a">Motivated sellers matched to active condo buyers</div>
    </div>
    <div id="matchmakerBody-a" class="matchmaker-cards"></div>
  </div>
</div>

          <div class="table-section">
            <div class="table-header">
              <div class="table-title">Unit Roster</div>
              <div class="table-sub" id="rosterSub-a">Owner of record, mailing address, and last sale per unit</div>
            </div>
            <div class="table-wrap">
              <table>
                <thead><tr><th>Unit</th><th>Owner</th><th>Mailing City/State</th><th>Last Sale Date</th><th>Last Sale Price</th></tr></thead>
                <tbody id="rosterBody-a"></tbody>
              </table>
            </div>
          </div>
        </div>

      </div>
    </div>
  </div>

  <!-- PANEL B -->
  <div class="panel collapsed" id="panel-b" data-panel="b">
    <div class="panel-scroll" id="scroll-b">
      <div class="app-shell">

        <div class="hero" id="hero-b">
          <div class="hero-eyebrow">MARTIN COUNTY · BUILDING-LEVEL VIEW</div>
          <h1 class="hero-title">Compare <span>Building</span></h1>
          <div class="hero-desc">Search a second building to compare side by side.</div>
        </div>

        <div class="search-panel">
          <label class="filter-label">Search Building Name</label>
          <div class="search-row">
            <input type="text" id="buildingSearch-b" class="filter-input" placeholder="e.g. Vista Pines, Kingswood..." autocomplete="off">
          </div>
          <div id="searchResults-b" class="search-results"></div>
        </div>

        <div id="dashboardArea-b" style="display:none">
          <div class="building-header">
            <div class="building-name" id="bldgName-b">—</div>
            <div class="building-address" id="bldgAddress-b">—</div>
          </div>

          <div class="kpi-strip">
            <div class="kpi-card"><div class="kpi-label">Total Units</div><div class="kpi-val teal" id="kpiUnits-b">—</div></div>
            <div class="kpi-card"><div class="kpi-label">Owner-Occupied</div><div class="kpi-val green" id="kpiOccupied-b">—</div></div>
            <div class="kpi-card"><div class="kpi-label">Investor / Non-Homestead</div><div class="kpi-val gold" id="kpiInvestor-b">—</div></div>
            <div class="kpi-card"><div class="kpi-label">Out-of-State Owners</div><div class="kpi-val violet" id="kpiOOS-b">—</div></div>
            <div class="kpi-card"><div class="kpi-label">Latest Avg Price</div><div class="kpi-val teal" id="kpiPrice-b">—</div></div>
            <div class="kpi-card"><div class="kpi-label">5-Yr Price Change</div><div class="kpi-val red" id="kpiTrend-b">—</div></div>
          </div>
          <div class="concentration-banner" id="concBanner-b"></div>

          <div class="table-section new-owners-section">
            <div class="table-header new-owners-header">
              <div>
                <div class="table-title">🔔 New Owner Alerts</div>
                <div class="table-sub" id="newOwnersSub-b">Recent sales — new owners to onboard</div>
              </div>
              <select class="days-select" id="newOwnersDays-b">
                <option value="30">Last 30 days</option>
                <option value="90" selected>Last 90 days</option>
                <option value="180">Last 6 months</option>
              </select>
            </div>
            <div class="table-wrap">
              <table>
                <thead><tr><th>Unit</th><th>New Owner</th><th>Sale Date</th><th>Sale Price</th><th>Mailing City/State</th></tr></thead>
                <tbody id="newOwnersBody-b"></tbody>
              </table>
            </div>
          </div>

          <div class="chart-section">
            <div class="chart-title">Price &amp; Sales Activity — 2015 to 2025</div>
            <div class="chart-sub">Average sale price and transaction volume within this building over time</div>
            <div class="chart-wrap"><canvas id="priceChart-b"></canvas></div>
          </div>

          <div class="chart-section">
            <div class="chart-title">Market Stress Index</div>
            <div class="chart-sub">Share of transfers at nominal ($100 or less) price — often family/trust transfers in older buildings, not necessarily financial distress. Baseline varies by building age and ownership demographics.</div>
            <div class="chart-wrap"><canvas id="stressChart-b"></canvas></div>
          </div>

          <div class="table-section">
  <div class="tab-nav">
    <button class="tab-btn active" data-tab="radar" onclick="switchTab('b','radar')">📡 Motivated Seller Radar</button>
    <button class="tab-btn" data-tab="matchmaker" onclick="switchTab('b','matchmaker')">🤝 Condo Matchmaker</button>
  </div>

  <div class="tab-panel active" id="tab-radar-b">
    <div class="table-header">
      <div class="table-sub" id="radarSub-b">Owners in this building scored likely to sell</div>
    </div>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Unit</th><th>Owner</th><th>Score</th><th>Purchase Price</th><th>Premium Paid</th><th>Hold</th><th>Signals</th></tr></thead>
        <tbody id="radarBody-b"></tbody>
      </table>
    </div>
  </div>

  <div class="tab-panel" id="tab-matchmaker-b">
    <div class="table-header">
      <div class="table-sub" id="matchmakerSub-b">Motivated sellers matched to active condo buyers</div>
    </div>
    <div id="matchmakerBody-b" class="matchmaker-cards"></div>
  </div>
</div>

          <div class="table-section">
            <div class="table-header">
              <div class="table-title">Unit Roster</div>
              <div class="table-sub" id="rosterSub-b">Owner of record, mailing address, and last sale per unit</div>
            </div>
            <div class="table-wrap">
              <table>
                <thead><tr><th>Unit</th><th>Owner</th><th>Mailing City/State</th><th>Last Sale Date</th><th>Last Sale Price</th></tr></thead>
                <tbody id="rosterBody-b"></tbody>
              </table>
            </div>
          </div>
        </div>

      </div>
    </div>
  </div>

</div>

<div class="modal-overlay" id="ownerModalOverlay" onclick="if(event.target===this) closeOwnerModal()">
  <div class="modal-box">
    <div class="modal-header">
      <div>
        <div class="modal-title" id="ownerModalTitle">Building Owners</div>
        <div class="modal-sub" id="ownerModalSub">—</div>
      </div>
      <button class="modal-close" onclick="closeOwnerModal()">&times;</button>
    </div>
    <div class="modal-body" id="ownerModalBody">Loading...</div>
  </div>
</div>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<script src="assets/js/app.js"></script>
</body>
</html>
