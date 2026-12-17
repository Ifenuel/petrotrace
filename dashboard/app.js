(function () {
  'use strict';

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const state = { data: null, ledger: 'all', severity: 'all' };

  const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
  const num = (value, digits = 1) => {
    if (value === null || value === undefined || value === '' || Number.isNaN(Number(value))) return null;
    return Number(value).toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits });
  };
  const bytes = (n) => {
    if (!n) return 'unknown size';
    if (n >= 1048576) return (n / 1048576).toFixed(1) + ' MB';
    if (n >= 1024) return (n / 1024).toFixed(0) + ' KB';
    return n + ' B';
  };
  const displayCountry = (name) => (name === 'United States' ? 'United States' : name);

  let toastTimer;
  function showToast(message) {
    const el = $('#toast');
    el.textContent = message;
    el.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove('show'), 2400);
  }

  /* Mobile menu */
  const menuBtn = $('#menu-btn');
  const mobileMenu = $('#mobile-menu');
  function setMenu(open) {
    menuBtn.setAttribute('aria-expanded', String(open));
    menuBtn.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
    mobileMenu.hidden = !open;
  }
  menuBtn.addEventListener('click', (event) => {
    event.stopPropagation();
    setMenu(mobileMenu.hidden);
  });
  mobileMenu.addEventListener('click', (event) => {
    if (event.target.closest('a')) setMenu(false);
  });
  document.addEventListener('click', (event) => {
    if (!mobileMenu.hidden && !event.target.closest('.site-header')) setMenu(false);
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && !mobileMenu.hidden) {
      setMenu(false);
      menuBtn.focus();
    }
  });
  window.addEventListener('resize', () => {
    if (window.innerWidth > 1000 && !mobileMenu.hidden) setMenu(false);
  });

  /* Copy link */
  function fallbackCopy(text) {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    let ok = false;
    try { ok = document.execCommand('copy'); } catch (err) { ok = false; }
    ta.remove();
    if (!ok) throw new Error('copy failed');
  }
  async function copyLink() {
    const url = window.location.href;
    try {
      if (navigator.clipboard && window.isSecureContext) await navigator.clipboard.writeText(url);
      else fallbackCopy(url);
      showToast('Link copied');
    } catch (err) {
      try {
        fallbackCopy(url);
        showToast('Link copied');
      } catch (err2) {
        showToast('Could not copy. Copy the address bar link.');
      }
    }
  }
  $$('[data-copy-link]').forEach((btn) => btn.addEventListener('click', copyLink));

  function renderSummary(data) {
    const s = data.summary;
    $('#issue-total').textContent = s.quality_issues ?? data.quality_issues.length;
    const assessed = $('#context-assessed');
    const reporting = $('#context-reporting');
    const revenue = $('#context-revenue');
    if (assessed) assessed.textContent = num(s.iea_assessed_companies, 0) || '113';
    if (reporting) reporting.textContent = num(s.iea_reporting_companies, 0) || '54';
    if (revenue && s.neiti_unresolved_revenue_usd_bn) revenue.textContent = '$' + Number(s.neiti_unresolved_revenue_usd_bn).toFixed(2) + 'bn';
    const stamp = $('#generated-stamp');
    if (stamp && data.generated_at) stamp.textContent = 'Last build: ' + data.generated_at.slice(0, 16).replace('T', ' ') + ' UTC';
  }

  /* Country ledger */
  function renderLedger(data) {
    const rows = data.reconciliation || [];
    const body = $('#recon-body');
    body.innerHTML = rows.map((r) => {
      const jodi = num(r.jodi_oil_million_bbl, 1);
      const wb = num(r.wb_oil_million_bbl, 1);
      const nuprc = num(r.nuprc_oil_million_bbl, 1);
      const flare = num(r.flare_bcm, 2);
      const intensity = num(r.flaring_intensity_m3_per_bbl, 2);
      const status = esc(r.reconciliation_status);
      return `<tr data-status="${status}">
        <td data-label="Country / year"><strong>${esc(displayCountry(r.country))}</strong><span>${esc(r.year)}</span></td>
        <td data-label="JODI crude"><span class="cell-value">${jodi ? jodi + ' M bbl' : '<span class="missing">Not published</span>'}</span></td>
        <td data-label="World Bank oil"><span class="cell-value">${wb ? wb + ' M bbl' : '<span class="missing">Not published</span>'}</span></td>
        <td data-label="NUPRC oil"><span class="cell-value">${nuprc ? nuprc + ' M bbl' : '<span class="missing">Not published</span>'}</span></td>
        <td data-label="Flaring"><span class="cell-value">${flare ? flare + ' bcm' : '<span class="missing">Not published</span>'}</span></td>
        <td data-label="Intensity"><span class="cell-value">${intensity ? intensity + ' m³/bbl' : '<span class="missing">Not published</span>'}</span></td>
        <td data-label="Status"><span class="status-badge status-${status}">${status}</span><span class="why">${esc(r.status_reason)}</span></td>
      </tr>`;
    }).join('');
    applyLedgerFilter(state.ledger);
  }
  function applyLedgerFilter(which) {
    state.ledger = which;
    const rows = $$('#recon-body tr');
    let shown = 0;
    rows.forEach((tr) => {
      const show = which === 'all' || tr.dataset.status === which;
      tr.hidden = !show;
      if (show) shown += 1;
    });
    const count = $('#ledger-count');
    if (count) count.textContent = `Showing ${shown} of ${rows.length} country-years`;
  }
  $$('#ledger-filters .chip').forEach((chip) => {
    chip.addEventListener('click', () => {
      $$('#ledger-filters .chip').forEach((c) => {
        const on = c === chip;
        c.classList.toggle('is-active', on);
        c.setAttribute('aria-pressed', String(on));
      });
      applyLedgerFilter(chip.dataset.filter || 'all');
    });
  });

  /* Charts */
  function renderCharts(data) {
    const yearRows = (data.reconciliation || []).filter((r) => r.year === 2025 && r.flaring_intensity_m3_per_bbl != null)
      .sort((a, b) => b.flaring_intensity_m3_per_bbl - a.flaring_intensity_m3_per_bbl);
    const maxIntensity = Math.max(...yearRows.map((r) => r.flaring_intensity_m3_per_bbl), 0.1);
    $('#intensity-chart').innerHTML = yearRows.map((r, i) => {
      const value = Number(r.flaring_intensity_m3_per_bbl);
      const cls = i === 0 ? 'is-top' : (value < 1 ? 'is-low' : '');
      const width = Math.max(2, (value / maxIntensity) * 100).toFixed(1);
      return `<div class="intensity-row ${cls}" title="${esc(r.country)}: ${num(value, 2)} m³ per barrel">
        <div class="intensity-name"><strong>${esc(displayCountry(r.country))}</strong><span>${esc(r.year)}</span></div>
        <div class="intensity-track"><div class="intensity-fill" style="width:${width}%"></div></div>
        <div class="intensity-val">${num(value, 2)}<span>m³/bbl</span></div>
      </div>`;
    }).join('');

    renderTrend(data);
  }

  function renderTrend(data) {
    const all = data.nigeria_flare_monthly || [];
    const monthly = all.filter((r) => Number(r.year) >= 2024);
    const svg = $('#trend-svg');
    const readout = $('#trend-readout');
    const foot = $('#trend-foot');
    if (!monthly.length) {
      foot.textContent = 'No monthly flare records were found.';
      return;
    }
    const chartEl = $('#trend-chart');
    const W = Math.max(300, Math.min(680, Math.round(chartEl.clientWidth || 680)));
    const compact = W < 460;
    const H = compact ? 250 : 270;
    const pad = compact ? { l: 36, r: 12, t: 14, b: 30 } : { l: 42, r: 16, t: 16, b: 32 };
    const vals = monthly.map((d) => Number(d.bcm) || 0);
    const vmax = Math.max(...vals, 0.1);
    const niceMax = Math.ceil(vmax * 5) / 5;
    const ticks = 4;
    const x = (i) => pad.l + (monthly.length === 1 ? 0 : (i / (monthly.length - 1)) * (W - pad.l - pad.r));
    const y = (v) => H - pad.b - (v / niceMax) * (H - pad.t - pad.b);
    const points = monthly.map((d, i) => [x(i), y(Number(d.bcm) || 0)]);
    const linePath = points.map((p, i) => `${i ? 'L' : 'M'}${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join(' ');
    const baseY = H - pad.b;
    const areaPath = `M${points[0][0].toFixed(1)} ${baseY.toFixed(1)} ` + points.map((p) => `L${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join(' ') + ` L${points[points.length - 1][0].toFixed(1)} ${baseY.toFixed(1)} Z`;
    const monthNames = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
    const shortMonth = (m) => {
      const parts = String(m).split('-');
      const mi = Number(parts[1]) - 1;
      return (monthNames[mi] || parts[1]) + ' ' + String(parts[0]).slice(2);
    };
    const tickIndexes = Array.from(new Set([0, Math.floor((monthly.length - 1) / 3), Math.floor(((monthly.length - 1) * 2) / 3), monthly.length - 1]));
    let svgHtml = `<defs><linearGradient id="trendGradient" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#ffb36b" stop-opacity="0.24"/><stop offset="100%" stop-color="#ffb36b" stop-opacity="0"/></linearGradient></defs>`;
    for (let i = 0; i <= ticks; i++) {
      const val = niceMax * (i / ticks);
      const yy = y(val);
      svgHtml += `<line class="trend-grid" x1="${pad.l}" y1="${yy.toFixed(1)}" x2="${W - pad.r}" y2="${yy.toFixed(1)}"/>`;
      svgHtml += `<text class="trend-axis" x="${pad.l - 8}" y="${(yy + 3).toFixed(1)}" text-anchor="end">${num(val, 2)}</text>`;
    }
    tickIndexes.forEach((idx) => {
      svgHtml += `<text class="trend-axis" x="${x(idx).toFixed(1)}" y="${H - 9}" text-anchor="${idx === 0 ? 'start' : (idx === monthly.length - 1 ? 'end' : 'middle')}">${esc(shortMonth(monthly[idx].month))}</text>`;
    });
    svgHtml += `<path class="trend-area" d="${areaPath}"/><path class="trend-line" d="${linePath}"/>`;
    points.forEach((p) => {
      svgHtml += `<circle class="trend-dot" cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="1.7"/>`;
    });
    svgHtml += `<line id="trend-guide" class="trend-guide" x1="0" y1="${pad.t}" x2="0" y2="${baseY}" opacity="0"/>`;
    svgHtml += `<circle id="trend-active" class="trend-dot is-active" cx="0" cy="0" r="4.5" opacity="0"/>`;
    svg.innerHTML = svgHtml;
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    svg.setAttribute('tabindex', '0');
    svg.setAttribute('aria-describedby', 'trend-readout');
    svg.style.touchAction = 'pan-y';

    const guide = $('#trend-guide');
    const activeDot = $('#trend-active');
    let activeIndex = monthly.length - 1;
    function setActive(index) {
      activeIndex = Math.max(0, Math.min(monthly.length - 1, index));
      const d = monthly[activeIndex];
      const p = points[activeIndex];
      guide.setAttribute('x1', p[0].toFixed(1));
      guide.setAttribute('x2', p[0].toFixed(1));
      guide.setAttribute('opacity', '1');
      activeDot.setAttribute('cx', p[0].toFixed(1));
      activeDot.setAttribute('cy', p[1].toFixed(1));
      activeDot.setAttribute('opacity', '1');
      readout.innerHTML = `<strong>${esc(d.month)}</strong> · ${num(d.bcm, 3)} bcm · ${esc(d.reporting_states)} reporting states`;
    }
    function fromPointer(event) {
      const rect = svg.getBoundingClientRect();
      if (!rect.width) return;
      const vbX = ((event.clientX - rect.left) / rect.width) * W;
      const ratio = (vbX - pad.l) / (W - pad.l - pad.r);
      setActive(Math.round(ratio * (monthly.length - 1)));
    }
    svg.addEventListener('pointermove', fromPointer);
    svg.addEventListener('pointerdown', fromPointer);
    svg.addEventListener('click', fromPointer);
    svg.addEventListener('keydown', (event) => {
      if (event.key === 'ArrowRight' || event.key === 'ArrowLeft') {
        event.preventDefault();
        setActive(activeIndex + (event.key === 'ArrowRight' ? 1 : -1));
      } else if (event.key === 'Home') {
        event.preventDefault(); setActive(0);
      } else if (event.key === 'End') {
        event.preventDefault(); setActive(monthly.length - 1);
      }
    });
    setActive(activeIndex);
    foot.textContent = `The file has ${all.length} monthly rows from ${all[0].month} to ${all[all.length - 1].month}. This view starts in 2024. The number of reporting states changes, so a lower month can mean fewer states in the file.`;
  }

  /* Nigeria */
  function renderNigeria(data) {
    const ops = data.nigeria_operator_flares || [];
    const maxShare = Math.max(...ops.map((o) => Number(o.share_of_reported_flaring_pct) || 0), 1);
    $('#operator-bars').innerHTML = ops.map((o) => {
      const share = Number(o.share_of_reported_flaring_pct) || 0;
      return `<div class="bar-row">
        <div class="bar-label"><strong>${esc(o.operator)}</strong><span>${esc(o.parent)} · ${num(o.flared_mmscf, 0)} MMscf</span></div>
        <div class="bar-track"><div class="bar-fill" style="width:${Math.max(2, (share / maxShare) * 100).toFixed(1)}%"></div></div>
        <div class="bar-val">${num(share, 1)}%</div>
      </div>`;
    }).join('');
    const top5Share = ops.reduce((sum, o) => sum + (Number(o.share_of_reported_flaring_pct) || 0), 0);
    const leader = ops[0];
    const bscf = $('#neiti-bscf');
    if (bscf) bscf.textContent = num(data.summary.neiti_reported_flaring_bscf, 2) || '190.55';
    $('#operator-foot').textContent = `The top five account for ${num(top5Share, 1)}% of the ${num(data.summary.neiti_reported_flaring_bscf, 2)} Bscf reported by NEITI. ${leader ? leader.operator + ' leads with ' + num(leader.flared_mmscf, 0) + ' MMscf (' + num(leader.flared_bcm, 3) + ' bcm).' : ''} Percentages are shares of total reported flaring, not shares of all flaring.`;

    const states = (data.nigeria_flare_states_latest || []).slice().sort((a, b) => Number(b.bcm) - Number(a.bcm));
    const totalBcm = states.reduce((sum, s) => sum + (Number(s.bcm) || 0), 0);
    const maxBcm = Math.max(...states.map((s) => Number(s.bcm) || 0), 0.001);
    const latestMonth = data.summary.latest_nigeria_flare_month || (states[0] && states[0].month) || '';
    $('#states-title').textContent = `Reported flaring by state · ${latestMonth}`;
    $('#latest-month').textContent = latestMonth;
    $('#latest-states').textContent = states.length;
    $('#latest-bcm').textContent = num(totalBcm, 3);
    $('#state-bars').innerHTML = states.map((s) => {
      const bcm = Number(s.bcm) || 0;
      return `<div class="bar-row">
        <div class="bar-label"><strong>${esc(s.state)}</strong><span>${num(s.mscf, 0)} MMscf</span></div>
        <div class="bar-track"><div class="bar-fill" style="width:${Math.max(2, (bcm / maxBcm) * 100).toFixed(1)}%"></div></div>
        <div class="bar-val">${num(bcm, 3)} bcm</div>
      </div>`;
    }).join('');

    renderSpills(data);
  }

  function renderSpills(data) {
    const monthly = data.nigeria_spills_monthly || [];
    const periods = new Map();
    monthly.forEach((r) => {
      const month = Number(String(r.month).slice(5, 7));
      const half = month <= 6 ? 1 : 2;
      const key = `${r.year}-H${half}`;
      if (!periods.has(key)) periods.set(key, { year: Number(r.year), half, count: 0 });
      periods.get(key).count += Number(r.spill_count) || 0;
    });
    const list = Array.from(periods.values()).sort((a, b) => a.year - b.year || a.half - b.half);
    const max = Math.max(...list.map((p) => p.count), 1);
    $('#spill-bars').innerHTML = list.map((p) => {
      const height = Math.max(4, Math.round((p.count / max) * 135));
      const label = `${String(p.year).slice(2)} H${p.half}`;
      const low = p.count < max * 0.35 ? 'is-low' : '';
      return `<div class="spill-col ${low}" title="${esc(label)}: ${p.count} spills reported">
        <span class="spill-val">${p.count}</span>
        <span class="spill-bar" style="height:${height}px"></span>
        <span class="spill-label">${esc(label)}</span>
      </div>`;
    }).join('');
    const total = monthly.reduce((sum, r) => sum + (Number(r.spill_count) || 0), 0);
    const summary = data.summary;
    $('#spill-foot').textContent = `${total.toLocaleString('en-US')} reported spills in the 2024 to 2026 file. ${summary.spill_missing_coordinates} records lack coordinates and ${summary.spill_missing_quantity} lack an estimated quantity. 2026 H2 includes records dated December 2026 and may be incomplete.`;
    const chart = $('#spill-bars');
    if (chart) chart.setAttribute('aria-label', `Half-year spill reports in Nigeria: ${list.map((p) => String(p.year).slice(2) + ' H' + p.half + ' ' + p.count).join(', ')}`);

    const map = new Map();
    (data.nigeria_operator_spills_recent || []).forEach((r) => {
      const name = r.company || 'Unknown';
      if (!map.has(name)) map.set(name, { company: name, qty: 0, count: 0, years: new Set() });
      const item = map.get(name);
      item.qty += Number(r.estimated_quantity) || 0;
      item.count += Number(r.spill_count) || 0;
      if (r.year) item.years.add(String(r.year));
    });
    const top = Array.from(map.values()).sort((a, b) => b.qty - a.qty).slice(0, 6);
    $('#spill-operators').innerHTML = top.map((o) => {
      const years = Array.from(o.years).sort().join(', ');
      return `<div class="mini-row">
        <div class="mini-name"><strong>${esc(o.company)}</strong><span>${esc(years)} · ${o.count} spill reports</span></div>
        <div class="mini-qty">${num(o.qty, 0)} bbl<span>estimated</span></div>
      </div>`;
    }).join('');
  }

  /* Company disclosures */
  function renderCompanies(data) {
    const list = data.company_scorecard || [];
    $('#company-grid').innerHTML = list.map((c) => {
      const score = Number(c.disclosure_score) || 0;
      const max = Number(c.disclosure_max) || 3;
      const cls = score === max ? 'is-full' : (score === 0 ? 'is-zero' : '');
      const tags = [
        ['Flaring volume', c.reports_total_flaring],
        ['Routine split', c.reports_routine_split],
        ['Methane', c.reports_methane]
      ].map(([label, value]) => `<span class="tag ${value === 'yes' ? 'yes' : ''}">${esc(label)}: ${value === 'yes' ? 'yes' : 'no'}</span>`).join('');
      const segments = Array.from({ length: max }, (_, i) => `<span class="score-seg ${i < score ? 'on' : ''}"></span>`).join('');
      const source = c.source_url
        ? `<a href="${esc(c.source_url)}" target="_blank" rel="noopener">Open source ↗</a>`
        : `<span>No public link recorded</span>`;
      return `<article class="company-card ${cls}">
        <div class="company-top">
          <div><h3>${esc(c.company)}</h3><div class="company-meta">${esc(c.country)} · ${esc(c.reporting_year)}</div></div>
          <div class="company-score"><strong>${score} / ${max}</strong><span>disclosure</span></div>
        </div>
        <div class="score-meter" role="img" aria-label="${score} of ${max} disclosure fields published">${segments}</div>
        <div class="disclosure-tags">${tags}</div>
        <p class="company-note">${esc(c.note || 'No note recorded.')}</p>
        <div class="company-foot"><span>${esc(c.source_name || 'Source')}${c.source_page ? ' · ' + esc(c.source_page) : ''}</span>${source}</div>
      </article>`;
    }).join('');
  }

  /* Quality issues */
  const severityRank = (value) => ({ HIGH: 0, MEDIUM: 1, LOW: 2 }[value] ?? 3);
  function renderIssues(data) {
    const list = (data.quality_issues || []).slice().sort((a, b) => severityRank(a.severity) - severityRank(b.severity) || String(a.issue_id).localeCompare(String(b.issue_id)));
    $('#issue-list').innerHTML = list.map((r) => {
      const severity = esc(r.severity || 'LOW');
      const source = r.source_url
        ? `<a href="${esc(r.source_url)}" target="_blank" rel="noopener">Open source ↗</a>`
        : '';
      return `<article class="issue-card" id="issue-${esc(r.issue_id)}" data-severity="${severity}">
        <div class="issue-left">
          <span class="status-badge status-${severity === 'HIGH' ? 'HOLD' : (severity === 'MEDIUM' ? 'CHECK' : 'OK')}">${severity}</span>
          <span class="mono-label">${esc(r.issue_type || 'ISSUE')}</span>
          <span class="mono-label">${esc(r.entity || '')} · ${esc(r.period || '')}</span>
        </div>
        <div class="issue-right">
          <p class="issue-desc">${esc(r.description || '')}</p>
          <p class="issue-action"><strong>Next step</strong>${esc(r.action || '')}</p>
          <div class="issue-source">${source}<span>${esc(r.source_name || '')}</span></div>
        </div>
      </article>`;
    }).join('');
    applySeverity(state.severity);
  }
  function applySeverity(which) {
    state.severity = which;
    const cards = $$('#issue-list .issue-card');
    let shown = 0;
    cards.forEach((card) => {
      const show = which === 'all' || card.dataset.severity === which;
      card.hidden = !show;
      if (show) shown += 1;
    });
    const count = $('#quality-count');
    if (count) count.textContent = `Showing ${shown} of ${cards.length} issues`;
  }
  $$('#quality-filters .chip').forEach((chip) => {
    chip.addEventListener('click', () => {
      $$('#quality-filters .chip').forEach((c) => {
        const on = c === chip;
        c.classList.toggle('is-active', on);
        c.setAttribute('aria-pressed', String(on));
      });
      applySeverity(chip.dataset.severity || 'all');
    });
  });
  $$('[data-jump-quality]').forEach((link) => {
    link.addEventListener('click', (event) => {
      event.preventDefault();
      const allChip = $$('#quality-filters .chip').find((c) => c.dataset.severity === 'all');
      if (allChip) allChip.click();
      const target = document.getElementById('issue-' + link.dataset.jumpQuality);
      if (target) {
        const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        target.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'center' });
        showToast('Showing the quality issue');
      }
    });
  });

  /* Sources */
  function renderSources(data) {
    const list = data.sources || [];
    $('#source-list').innerHTML = list.map((s) => {
      const hash = String(s.sha256 || '');
      return `<article class="source-card">
        <span class="source-pub">${esc(s.publisher || 'Source')}</span>
        <h3>${esc(s.title || 'Untitled source')}</h3>
        <div class="source-meta" title="SHA-256: ${esc(hash)}">${bytes(s.bytes)} · sha256 ${esc(hash.slice(0, 16))}…</div>
        <a href="${esc(s.url || '#')}" target="_blank" rel="noopener">Open source</a>
      </article>`;
    }).join('');
  }

  /* Tabs */
  const tabs = $$('.tab');
  function selectTab(tab, focus) {
    tabs.forEach((t) => {
      const on = t === tab;
      t.classList.toggle('is-active', on);
      t.setAttribute('aria-selected', String(on));
      t.tabIndex = on ? 0 : -1;
      const panel = document.getElementById(t.getAttribute('aria-controls'));
      if (panel) panel.hidden = !on;
    });
    if (focus) tab.focus();
  }
  tabs.forEach((tab, index) => {
    tab.addEventListener('click', () => selectTab(tab));
    tab.addEventListener('keydown', (event) => {
      let next = null;
      if (event.key === 'ArrowRight') next = (index + 1) % tabs.length;
      else if (event.key === 'ArrowLeft') next = (index - 1 + tabs.length) % tabs.length;
      else if (event.key === 'Home') next = 0;
      else if (event.key === 'End') next = tabs.length - 1;
      if (next !== null) {
        event.preventDefault();
        selectTab(tabs[next], true);
      }
    });
  });

  /* Load data */
  async function init() {
    try {
      const response = await fetch('data.json', { cache: 'no-store' });
      if (!response.ok) throw new Error('HTTP ' + response.status);
      const data = await response.json();
      state.data = data;
      renderSummary(data);
      renderLedger(data);
      renderCharts(data);
      renderNigeria(data);
      renderCompanies(data);
      renderIssues(data);
      renderSources(data);
    } catch (err) {
      const lede = $('.hero-lede');
      if (lede) lede.textContent = 'The data file could not load. Open dashboard/data.json directly, then reload this page.';
      showToast('Data could not load');
      console.error(err);
    }
  }
  init();
})();
