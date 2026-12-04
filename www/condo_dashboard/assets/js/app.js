'use strict';

const searchTimeouts = {};
const chartInstances = {};
let splitActive = false;
let scrollSynced = false;
let isSyncScrolling = false; // re-entrancy guard for synced scroll

function fmtMoney(v) {
    const n = parseFloat(v) || 0;
    if (!n) return '—';
    if (n >= 1000000) return '$' + (n/1000000).toFixed(2) + 'M';
    return '$' + Math.round(n/1000) + 'K';
}
function fmtPct(n, d) { return d > 0 ? Math.round(n * 100 / d) + '%' : '—'; }
function esc(s) { return String(s||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }

// ── Search + Load (parameterized by panel: 'a' or 'b') ─────────────
function initPanel(panel) {
    const searchInput = document.getElementById('buildingSearch-' + panel);
    const searchResults = document.getElementById('searchResults-' + panel);

    searchInput.addEventListener('input', () => {
        clearTimeout(searchTimeouts[panel]);
        const q = searchInput.value.trim();
        if (q.length < 2) { searchResults.innerHTML = ''; return; }
        searchTimeouts[panel] = setTimeout(() => doSearch(panel, q), 300);
    });

    document.getElementById('newOwnersDays-' + panel).addEventListener('change', () => loadNewOwners(panel));
}

async function doSearch(panel, q) {
    const searchResults = document.getElementById('searchResults-' + panel);
    try {
        const res = await fetch('api/data.php?mode=search&q=' + encodeURIComponent(q));
        const data = await res.json();
        if (!data.success || !data.buildings.length) {
            searchResults.innerHTML = '<div class="search-empty">No buildings found.</div>';
            return;
        }
        searchResults.innerHTML = data.buildings.map(b => `
            <div class="search-result-row" data-name="${esc(b.name)}" data-county="${esc(b.county)}">
                <div class="sr-name">${esc(b.name)} <span class="sr-county">${esc(b.county)}</span></div>
                <div class="sr-meta">${esc(b.address)}, ${esc(b.city)} · ${b.unit_count} units</div>
            </div>
        `).join('');
        searchResults.querySelectorAll('.search-result-row').forEach(row => {
            row.addEventListener('click', () => loadBuilding(panel, row.dataset.name, row.dataset.county));
        });
    } catch (e) {
        searchResults.innerHTML = '<div class="search-empty">Search failed.</div>';
    }
}

function getCounty(panel) {
    return document.getElementById('buildingSearch-' + panel).dataset.county || 'Martin';
}

async function loadBuilding(panel, name, county) {
    document.getElementById('searchResults-' + panel).innerHTML = '';
    document.getElementById('buildingSearch-' + panel).value = name;
    document.getElementById('buildingSearch-' + panel).dataset.county = county || 'Martin';
    document.getElementById('dashboardArea-' + panel).style.display = 'block';
    document.getElementById('bldgName-' + panel).textContent = 'Loading...';

    try {
        const res = await fetch('api/data.php?mode=building&name=' + encodeURIComponent(name) + '&county=' + encodeURIComponent(getCounty(panel)));
        const data = await res.json();
        if (!data.success) { document.getElementById('bldgName-' + panel).textContent = 'Error loading building'; return; }

        document.getElementById('bldgName-' + panel).textContent = data.info.SubdivisionDescription;
        document.getElementById('bldgAddress-' + panel).textContent =
            data.info.SiteAddress + ', ' + data.info.SitusCity + ' · ' + data.info.unit_count + ' units';

        document.getElementById('kpiUnits-' + panel).textContent = data.info.unit_count;
        document.getElementById('kpiOccupied-' + panel).textContent = fmtPct(data.occupancy.homestead_units, data.occupancy.total_units);
        document.getElementById('kpiInvestor-' + panel).textContent = fmtPct(data.occupancy.total_units - data.occupancy.homestead_units, data.occupancy.total_units);
        document.getElementById('kpiOOS-' + panel).textContent = fmtPct(data.absentee.out_of_state_units, data.absentee.total_units);

        const trend = data.priceTrend || [];
        const latest = trend.length ? trend[trend.length - 1] : null;
        const fiveYrAgo = trend.find(t => latest && t.yr === latest.yr - 5);
        document.getElementById('kpiPrice-' + panel).textContent = latest ? fmtMoney(latest.avg_price) : '—';
        if (latest && fiveYrAgo && latest.avg_price > 0 && fiveYrAgo.avg_price > 0) {
            const chg = Math.round((latest.avg_price - fiveYrAgo.avg_price) / fiveYrAgo.avg_price * 100);
            const el = document.getElementById('kpiTrend-' + panel);
            el.textContent = (chg >= 0 ? '+' : '') + chg + '%';
            el.className = 'kpi-val ' + (chg >= 0 ? 'green' : 'red');
        } else {
            document.getElementById('kpiTrend-' + panel).textContent = '—';
        }

        const conc = data.concentration;
        const concBanner = document.getElementById('concBanner-' + panel);
        if (conc && conc.top_owner_name && conc.total_units_checked > 0 && conc.rule_basis !== 'waived') {
            const limitText = conc.rule_basis === 'unit_count'
                ? conc.threshold_units + ' unit' + (conc.threshold_units === 1 ? '' : 's') + ' (small-project rule)'
                : conc.threshold_pct + '% of units';
            if (conc.at_risk) {
                const overText = conc.rule_basis === 'unit_count'
                    ? conc.top_owner_units + ' units'
                    : conc.top_owner_pct + '% of units';
                concBanner.innerHTML = '<div class="conc-risk">⚠ Warrantability risk: <strong>' + esc(conc.top_owner_name) + '</strong> owns ' +
                    overText + ', exceeding the single-entity concentration limit of ' + limitText +
                    ' for conventional financing (Fannie Mae Selling Guide B4-2.2-02).</div>';
            } else {
                const heldText = conc.rule_basis === 'unit_count'
                    ? conc.top_owner_units + ' unit' + (conc.top_owner_units === 1 ? '' : 's')
                    : conc.top_owner_pct + '% of units';
                concBanner.innerHTML = '<div class="conc-ok">✓ Warrantable: largest owner (<strong>' + esc(conc.top_owner_name) + '</strong>) holds ' +
                    heldText + ', within the single-entity concentration limit of ' + limitText + '.</div>';
            }
        } else {
            concBanner.innerHTML = '';
        }

        renderPriceChart(panel, trend);
        renderRoster(panel, data.roster || [], data.info.unit_count);
        loadNewOwners(panel);
        loadMotivatedSellers(panel);
        loadCondoMatchmaker(panel);
        loadStressIndex(panel);

    } catch (e) {
        document.getElementById('bldgName-' + panel).textContent = 'Failed to load building data';
    }
}

async function loadStressIndex(panel) {
    const name = document.getElementById('buildingSearch-' + panel).value.trim();
    if (!name) return;
    try {
        const res = await fetch('api/data.php?mode=stress_index&name=' + encodeURIComponent(name) + '&county=' + encodeURIComponent(getCounty(panel)));
        const data = await res.json();
        if (!data.success) return;
        renderStressChart(panel, data.stress || []);
    } catch (e) { /* silent - non-critical widget */ }
}

function renderStressChart(panel, stress) {
    const el = document.getElementById('stressChart-' + panel);
    const key = 'stress-' + panel;
    if (chartInstances[key]) chartInstances[key].destroy();
    chartInstances[key] = new Chart(el, {
        data: {
            labels: stress.map(s => s.yr),
            datasets: [
                { type: 'bar', label: 'Transactions', data: stress.map(s => s.transactions), backgroundColor: 'rgba(148,163,184,0.15)', borderColor: 'rgba(148,163,184,0.3)', borderWidth: 1, yAxisID: 'y2' },
                { type: 'line', label: 'Nominal Transfer %', data: stress.map(s => parseFloat(s.stress_pct)), borderColor: '#EF4444', backgroundColor: 'rgba(239,68,68,0.08)', borderWidth: 2.5, pointRadius: 4, pointBackgroundColor: '#EF4444', tension: 0.3, yAxisID: 'y1', fill: true },
            ]
        },
        options: {
            responsive: true, maintainAspectRatio: false, interaction: { mode: 'index', intersect: false },
            plugins: { legend: { position: 'top' } },
            scales: {
                y1: { position: 'left', ticks: { callback: v => v + '%' }, grid: { color: '#1B2D4F' } },
                y2: { position: 'right', grid: { display: false } },
                x: { grid: { color: '#1B2D4F' } }
            }
        }
    });
}
function switchTab(panel, tab) {
    ['a', 'b'].forEach(p => {
        document.querySelectorAll('#panel-' + p + ' .tab-btn').forEach(btn => {
            btn.classList.toggle('active', btn.dataset.tab === tab);
        });
        const radarPanel = document.getElementById('tab-radar-' + p);
        const matchPanel = document.getElementById('tab-matchmaker-' + p);
        if (radarPanel) radarPanel.classList.toggle('active', tab === 'radar');
        if (matchPanel) matchPanel.classList.toggle('active', tab === 'matchmaker');
    });
}

async function loadCondoMatchmaker(panel) {
    const name = document.getElementById('buildingSearch-' + panel).value.trim();
    const body = document.getElementById('matchmakerBody-' + panel);
    if (!name) return;
    body.innerHTML = '<div class="mm-loading">Matching sellers to buyers...</div>';
    try {
        const res = await fetch('api/data.php?mode=condo_matches&name=' + encodeURIComponent(name) + '&county=' + encodeURIComponent(getCounty(panel)));
        const data = await res.json();
        if (!data.success) { body.innerHTML = ''; return; }
        if (data.not_available) {
            document.getElementById('matchmakerSub-' + panel).textContent = '';
            body.innerHTML = '<div class="mm-empty">' + esc(data.message || 'Not available for this county.') + '</div>';
            return;
        }
        const sellers = (data.sellers || []).filter(s => s.matched_buyers && s.matched_buyers.length);

        document.getElementById('matchmakerSub-' + panel).textContent =
            sellers.length + ' seller' + (sellers.length === 1 ? '' : 's') + ' with active buyer matches · ' +
            (data.total_condo_buyers || 0) + ' condo buyers tracked county-wide';

        if (!sellers.length) {
            body.innerHTML = '<div class="mm-empty">No current buyer matches for this building\'s motivated sellers.</div>';
            return;
        }

        body.innerHTML = sellers.map(s => `
            <div class="mm-card">
                <div class="mm-seller">
                    <div class="mm-seller-label">MOTIVATED SELLER</div>
                    <div class="mm-seller-name">${esc((s.CurrentOwner || '—').trim())}</div>
                    <div class="mm-seller-meta">Unit ${esc(s.CondoUnit || '—')} · ${fmtMoney(s.SalePrice)} · Score ${s.score}</div>
                </div>
                <div class="mm-arrow">⟷</div>
                <div class="mm-buyers">
                    ${s.matched_buyers.map(b => `
                        <div class="mm-buyer-row">
                            <div class="mm-buyer-score">${b.match_score}</div>
                            <div class="mm-buyer-info">
                                <div class="mm-buyer-name">${esc((b.BuyerName || '—').trim())}</div>
                                <div class="mm-buyer-meta">${esc(b.PrimaryCity || '')} · ${fmtMoney(b.MinPrice)}–${fmtMoney(b.MaxPrice)} · ${b.PurchasesSince2020} buys since 2020${b.MailState && b.MailState !== 'FL' ? ' · <span class="oos-tag">' + esc(b.MailState) + '</span>' : ''}</div>
                            </div>
                        </div>
                    `).join('')}
                </div>
            </div>
        `).join('');
    } catch (e) {
        body.innerHTML = '<div class="mm-empty">Failed to load matches.</div>';
    }
}

async function loadMotivatedSellers(panel) {
    const name = document.getElementById('buildingSearch-' + panel).value.trim();
    if (!name) return;
    try {
        const res = await fetch('api/data.php?mode=motivated_sellers&name=' + encodeURIComponent(name) + '&county=' + encodeURIComponent(getCounty(panel)));
        const data = await res.json();
        if (!data.success) return;
        if (data.not_available) {
            document.getElementById('radarSub-' + panel).textContent = '';
            document.getElementById('radarBody-' + panel).innerHTML = '<tr><td colspan="7" class="empty-row">' + esc(data.message || 'Not available for this county.') + '</td></tr>';
            return;
        }
        const rows = data.sellers || [];
        document.getElementById('radarSub-' + panel).textContent =
            rows.length + ' scored candidate' + (rows.length === 1 ? '' : 's') + ' in this building';
        document.getElementById('radarBody-' + panel).innerHTML = rows.length ? rows.map(r => {
            const scoreClass = r.score >= 60 ? 'hot' : r.score >= 45 ? 'warm' : 'mod';
            const prem = parseFloat(r.PremiumPaid) || 0;
            const isOOS = r.MailState && r.MailState !== 'FL';
            return `<tr>
                <td class="mono">${esc(r.CondoUnit || '—')}</td>
                <td>${esc((r.CurrentOwner || '—').trim())} ${isOOS ? '<span class="oos-tag">' + esc(r.MailState) + '</span>' : ''}</td>
                <td><span class="score-pill ${scoreClass}">${r.score}</span></td>
                <td class="gold">${fmtMoney(r.SalePrice)}</td>
                <td class="${prem >= 0 ? 'green' : 'red'}">${prem >= 0 ? '+' : ''}${prem.toFixed(0)}%</td>
                <td class="small">${(r.days_held / 365).toFixed(1)}yr</td>
                <td class="small reasons">${esc(r.score_reasons || '—')}</td>
            </tr>`;
        }).join('') : '<tr><td colspan="7" class="empty-row">No scored candidates found in this building.</td></tr>';
    } catch (e) { /* silent - non-critical widget */ }
}

async function loadNewOwners(panel) {
    const name = document.getElementById('buildingSearch-' + panel).value.trim();
    const days = document.getElementById('newOwnersDays-' + panel).value;
    if (!name) return;
    try {
        const res = await fetch('api/data.php?mode=new_owners&name=' + encodeURIComponent(name) + '&days=' + days + '&county=' + encodeURIComponent(getCounty(panel)));
        const data = await res.json();
        if (!data.success) return;
        const rows = data.newOwners || [];
        document.getElementById('newOwnersSub-' + panel).textContent =
            rows.length + ' new owner' + (rows.length === 1 ? '' : 's') + ' in the last ' + days + ' days';
        document.getElementById('newOwnersBody-' + panel).innerHTML = rows.length ? rows.map(r => {
            const daysAgo = Math.floor((Date.now() - new Date(r.SaleDate)) / 86400000);
            const isRecent = daysAgo <= 30;
            const isOOS = r.MailState && r.MailState !== 'FL';
            return `<tr>
                <td class="mono">${esc(r.CondoUnit || '—')}</td>
                <td>${esc((r.new_owner || '—').trim())} ${isRecent ? '<span class="new-badge">NEW</span>' : ''}</td>
                <td class="small">${String(r.SaleDate||'').substring(0,10)}</td>
                <td class="gold">${fmtMoney(r.SalePrice)}</td>
                <td class="${isOOS ? 'oos' : ''}">${esc(r.MailCity || '—')}${r.MailState ? ', ' + esc(r.MailState) : ''}</td>
            </tr>`;
        }).join('') : '<tr><td colspan="5" class="empty-row">No new owners in this window.</td></tr>';
    } catch (e) { /* silent - non-critical widget */ }
}

function renderPriceChart(panel, trend) {
    const el = document.getElementById('priceChart-' + panel);
    if (chartInstances[panel]) chartInstances[panel].destroy();
    chartInstances[panel] = new Chart(el, {
        data: {
            labels: trend.map(t => t.yr),
            datasets: [
                { type: 'bar', label: 'Sales', data: trend.map(t => t.sales), backgroundColor: 'rgba(201,168,76,0.25)', borderColor: 'rgba(201,168,76,0.5)', borderWidth: 1, yAxisID: 'y2' },
                { type: 'line', label: 'Avg Sale Price', data: trend.map(t => t.avg_price), borderColor: '#2ABFB0', backgroundColor: 'rgba(42,191,176,0.08)', borderWidth: 2.5, pointRadius: 4, pointBackgroundColor: '#2ABFB0', tension: 0.3, yAxisID: 'y1', fill: true },
            ]
        },
        options: {
            responsive: true, maintainAspectRatio: false, interaction: { mode: 'index', intersect: false },
            plugins: { legend: { position: 'top' } },
            scales: {
                y1: { position: 'left', ticks: { callback: v => fmtMoney(v) }, grid: { color: '#1B2D4F' } },
                y2: { position: 'right', grid: { display: false } },
                x: { grid: { color: '#1B2D4F' } }
            }
        }
    });
}

function renderRoster(panel, roster, totalUnits) {
    document.getElementById('rosterSub-' + panel).textContent = `Showing ${roster.length} of ${totalUnits} units`;
    document.getElementById('rosterBody-' + panel).innerHTML = roster.map(r => {
        const isOOS = r.MailState && r.MailState !== 'FL';
        return `<tr>
            <td class="mono">${esc(r.CondoUnit || '—')}</td>
            <td>${esc((r.Owner1 || '—').trim())}</td>
            <td class="${isOOS ? 'oos' : ''}">${esc(r.MailCity || '—')}${r.MailState ? ', ' + esc(r.MailState) : ''}</td>
            <td class="small">${r.last_sale_date ? String(r.last_sale_date).substring(0,10) : '—'}</td>
            <td class="gold">${fmtMoney(r.last_sale_price)}</td>
        </tr>`;
    }).join('');
}

// ── Split View Toggle ────────────────────────────────────────────
const compareContainer = document.getElementById('compareContainer');
const splitToggleBtn = document.getElementById('splitToggleBtn');
const splitBtnIcon = document.getElementById('splitBtnIcon');
const splitBtnLabel = document.getElementById('splitBtnLabel');

function setSplitView(active) {
    splitActive = active;
    compareContainer.classList.toggle('split-active', active);
    splitBtnIcon.textContent = active ? '⊟' : '⊞';
    splitBtnLabel.textContent = active ? 'Exit Compare' : 'Compare Buildings';
    if (!active) setScrollSync(false); // sync only makes sense in split view
}

splitToggleBtn.addEventListener('click', () => setSplitView(!splitActive));

// ── Scroll Sync ──────────────────────────────────────────────────
const scrollA = document.getElementById('scroll-a');
const scrollB = document.getElementById('scroll-b');
const syncIndicator = document.getElementById('scrollSyncIndicator');

function setScrollSync(on) {
    scrollSynced = on;
    syncIndicator.style.display = on ? 'flex' : 'none';
}

function handleSyncScroll(source, target) {
    return () => {
        if (!scrollSynced || isSyncScrolling) return;
        isSyncScrolling = true;
        target.scrollTop = source.scrollTop;
        requestAnimationFrame(() => { isSyncScrolling = false; });
    };
}
scrollA.addEventListener('scroll', handleSyncScroll(scrollA, scrollB));
scrollB.addEventListener('scroll', handleSyncScroll(scrollB, scrollA));

// ── Keyboard Shortcuts ───────────────────────────────────────────
document.addEventListener('keydown', (e) => {
    const inInput = document.activeElement && (document.activeElement.tagName === 'INPUT' || document.activeElement.tagName === 'TEXTAREA');

    // Ctrl/Cmd+Shift+D — toggle split view (works even while typing, since it's a deliberate combo)
    if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key.toLowerCase() === 'd') {
        e.preventDefault();
        setSplitView(!splitActive);
        return;
    }
    // Ctrl/Cmd+Shift+L — toggle scroll sync (only meaningful in split view)
    if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key.toLowerCase() === 'l') {
        if (!splitActive) return;
        e.preventDefault();
        setScrollSync(!scrollSynced);
        return;
    }
    // Escape — exit split view
    if (e.key === 'Escape' && splitActive && !inInput) {
        setSplitView(false);
    }
});

initPanel('a');
initPanel('b');

// Force Chart.js to recompute canvas size for print layout, then restore after
window.addEventListener('beforeprint', () => {
    Object.values(chartInstances).forEach(c => { if (c) c.resize(); });
});
window.addEventListener('afterprint', () => {
    Object.values(chartInstances).forEach(c => { if (c) c.resize(); });
});

document.getElementById('bldgName-a').onclick = () => openOwnerModal('a');
document.getElementById('bldgName-b').onclick = () => openOwnerModal('b');

async function openOwnerModal(panel) {
    const name = document.getElementById('buildingSearch-' + panel).value.trim();
    if (!name) return;

    const overlay = document.getElementById('ownerModalOverlay');
    const title = document.getElementById('ownerModalTitle');
    const sub = document.getElementById('ownerModalSub');
    const body = document.getElementById('ownerModalBody');

    title.textContent = name;
    sub.textContent = 'Loading owner data...';
    body.innerHTML = '<div class="mm-loading">Looking up owners...</div>';
    overlay.classList.add('active');

    try {
        const res = await fetch('api/data.php?mode=owner_portfolio&name=' + encodeURIComponent(name) + '&county=' + encodeURIComponent(getCounty(panel)));
        const data = await res.json();
        if (!data.success) {
            sub.textContent = '';
            body.innerHTML = '<div class="mm-empty">Could not load owner data.</div>';
            return;
        }
        if (data.not_available) {
            sub.textContent = '';
            body.innerHTML = '<div class="mm-empty">' + esc(data.message || 'Not available for this county.') + '</div>';
            return;
        }

        sub.textContent = data.total_units + ' units · ' + data.unique_owners + ' unique owner' + (data.unique_owners === 1 ? '' : 's');

        const top = data.owners[0];
        let banner = '';
        if (top && data.total_units > 0 && (top.units_in_building / data.total_units) >= 0.5) {
            banner = '<div class="owner-dominant-banner">⚠ This building appears to be majority-owned by a single entity: <strong>' + esc(top.display_name) + '</strong> (' + top.pct_of_building + '% of units)</div>';
        }

        const rows = data.owners.map(o => `
            <div class="owner-row">
                <div>
                    <span class="owner-name">${esc(o.display_name)}</span>
                    <span class="owner-type">${esc(o.entity_type)}</span>
                </div>
                <div class="owner-stats">
                    <div class="owner-units">${o.units_in_building} unit${o.units_in_building === 1 ? '' : 's'} here</div>
                    <div>${o.county_wide_parcels} parcel${o.county_wide_parcels === 1 ? '' : 's'} county-wide${o.is_bulk_owner ? ' · bulk owner' : ''}</div>
                </div>
            </div>
        `).join('');

        body.innerHTML = banner + (rows || '<div class="mm-empty">No owner data available for this building.</div>');
    } catch (e) {
        sub.textContent = '';
        body.innerHTML = '<div class="mm-empty">Failed to load owner data.</div>';
    }
}

function closeOwnerModal() {
    document.getElementById('ownerModalOverlay').classList.remove('active');
}
