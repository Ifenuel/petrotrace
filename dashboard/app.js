(function () {
  'use strict';

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const state = {
    data: null,
    metric: 'flared',
    group: 'top15',
    selected: 'NEPL',
    trendMetric: 'gas_produced_bscf',
    table: { q: '', filter: 'all', sort: 'flared', page: 1, pageSize: 10 }
  };

  const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
  const n = (value) => {
    if (value === null || value === undefined || value === '' || Number.isNaN(Number(value))) return null;
    return Number(value);
  };
  const fmt = (value, digits = 1) => {
    const v = n(value);
    if (v === null) return null;
    return v.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits });
  };
  const missing = '<span class="missing">Not published</span>';
  const show = (value, digits, suffix = '') => {
    const text = fmt(value, digits);
    return text === null ? missing : text + (suffix ? ' ' + suffix : '');
  };
  const shortMonth = (month) => {
    const parts = String(month || '').split('-');
    const names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
    return (names[Number(parts[1]) - 1] || parts[1] || '') + ' ' + String(parts[0] || '').slice(2);
  };

  let toastTimer;
  function toast(message) {
    const el = $('#toast');
    if (!el) return;
    el.textContent = message;
    el.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove('show'), 2300);
  }

  /* Mobile menu */
  const menuBtn = $('#menu-btn');
  const mobileMenu = $('#mobile-menu');
  function setMenu(open) {
    if (!menuBtn || !mobileMenu) return;
    menuBtn.setAttribute('aria-expanded', String(open));
    menuBtn.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
    mobileMenu.hidden = !open;
  }
  if (menuBtn && mobileMenu) {
    menuBtn.addEventListener('click', (event) => { event.stopPropagation(); setMenu(mobileMenu.hidden); });
    mobileMenu.addEventListener('click', (event) => { if (event.target.closest('a')) setMenu(false); });
    document.addEventListener('click', (event) => { if (!mobileMenu.hidden && !event.target.closest('.site-header')) setMenu(false); });
    document.addEventListener('keydown', (event) => { if (event.key === 'Escape' && !mobileMenu.hidden) { setMenu(false); menuBtn.focus(); } });
    window.addEventListener('resize', () => { if (window.innerWidth > 980 && !mobileMenu.hidden) setMenu(false); });
  }

  function renderSummary(d) {
    const s = d.summary;
    const set = (id, html) => { const el = $('#' + id); if (el) el.innerHTML = html; };
    set('hero-nepl', fmt(s.nepl_flared_bscf, 2) + '<span>Bscf</span>');
    set('hero-top5', fmt(s.top5_share_pct, 1) + '<span>%</span>');
    set('hero-excess', fmt(s.excess_bscf_above_national_avg, 1) + '<span>Bscf</span>');
    set('stat-gas', esc(s.gas_companies));
    set('stat-oil', esc(s.oil_companies));
    set('stat-both', esc(s.matched_operators));
    const trackerMonth = String(s.latest_tracker_month || '').split('-');
    const monthNames = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
    set('stat-tracker', esc((monthNames[Number(trackerMonth[1]) - 1] || trackerMonth[1] || '') + ' ' + (trackerMonth[0] || '')));
    set('f-nepl-flared', fmt(s.nepl_flared_bscf, 2) + ' Bscf');
    set('f-nepl-share', fmt(s.nepl_share_pct, 1) + '%');
    set('f-nepl-own', fmt(s.nepl_pct_own_gas_flared, 2) + '%');
    set('f-nepl-intensity', fmt(s.nepl_intensity_m3_per_bbl, 1) + ' m³/bbl');
    set('f-nat-intensity', fmt(s.national_intensity_m3_per_bbl, 1) + ' m³/bbl');
    set('f-gas-growth', fmt(s.gas_production_growth_2024_2025_pct, 1) + '%');
    set('f-flare-growth', fmt(s.flaring_growth_2024_2025_pct, 1) + '%');
    set('f-pct-2024', fmt(s.pct_flared_2024, 2) + '%');
    set('f-pct-2025', fmt(s.pct_flared, 2) + '%');
    set('compare-gas', fmt(s.gas_produced_bscf, 1) + ' Bscf');
    set('compare-flared', fmt(s.flared_bscf, 2) + ' Bscf');
    set('compare-pct', fmt(s.pct_flared, 2) + '%');
    set('compare-oil', fmt(s.oil_plus_condensate_bbl / 1e6, 1) + ' M bbl');
    set('compare-gas-note', 'Up ' + fmt(s.gas_production_growth_2024_2025_pct, 1) + '% from 2024');
    set('compare-flared-note', 'Up ' + fmt(s.flaring_growth_2024_2025_pct, 1) + '% from 2024');
    set('compare-pct-note', 'Up from ' + fmt(s.pct_flared_2024, 2) + '% in 2024');
    set('ctx-wb', fmt(s.world_bank_flare_2025_bcm, 2) + ' bcm');
    set('ctx-neiti', fmt(s.neiti_flared_bscf_2024, 2) + ' Bscf');
    set('ctx-excess', fmt(s.excess_bscf_above_national_avg, 1) + ' Bscf');
    const rows = d.operator_gap_2025 || [];
    const antan = rows.find((r) => r.operator_key === 'ANTAN');
    const gen = rows.find((r) => r.operator_key === 'GENERAL HYDRO');
    const sepnu = rows.find((r) => r.operator_key === 'SEPNU');
    if (antan) { set('f-antan-pct', fmt(antan.pct_of_own_gas_flared, 2) + '%'); set('f-antan-intensity', fmt(antan.flare_intensity_m3_per_bbl, 1) + ' m³/bbl'); }
    if (gen) set('f-gen-pct', fmt(gen.pct_of_own_gas_flared, 2) + '%');
    if (sepnu) set('f-sepnu-flared', fmt(sepnu.flared_mmscf / 1000, 2) + ' Bscf');
    const stamp = $('#generated-stamp');
    if (stamp && d.generated_at) stamp.textContent = 'Last build: ' + d.generated_at.slice(0, 16).replace('T', ' ') + ' UTC';
  }

  function renderRainoil(d) {
    const grid = $('#raionil-grid');
    const r = (d.raionil_watchlist || [])[0];
    if (!grid || !r) return;
    grid.innerHTML = `
      <article class="watch-card">
        <span class="mono-label">COMPANY RECORD / WATCHLIST</span>
        <h3>${esc(r.company)}</h3>
        <span class="status-badge">HOLD · outside upstream table</span>
        <p><strong>${esc(r.segment)}.</strong> ${esc(r.public_profile)}</p>
        <ul class="watch-facts">
          <li><span>2025 gas table</span><span>${esc(r.upstream_gas_2025)}</span></li>
          <li><span>2025 oil table</span><span>${esc(r.upstream_oil_2025)}</span></li>
          <li><span>NEITI 2024 audit</span><span>${esc(r.neiti_2024_record)}</span></li>
          <li><span>2025 licensing round</span><span>${esc(r.licensing_2025_status)}</span></li>
        </ul>
        <div class="raionil-links">
          <a class="btn btn-ghost btn-small" href="${esc(r.source_url)}" target="_blank" rel="noopener">NUPRC bidders PDF</a>
          <a class="btn btn-ghost btn-small" href="${esc(r.secondary_source_url)}" target="_blank" rel="noopener">Rainoil website</a>
        </div>
      </article>
      <article class="watch-card">
        <span class="mono-label">WHY THIS RECORD MATTERS</span>
        <h3>Rainoil is a downstream company. The current upstream tables do not list it.</h3>
        <p>A zero in this chart would say Rainoil reported no flaring. The truthful status is <strong>outside the upstream reporting table</strong>. Rainoil sells and stores petrol, diesel, kerosene and LPG, and it runs retail outlets and depots. Those activities are not the same as upstream oil and gas production.</p>
        <p>The 2025 licensing round is the bridge to watch. Rainoil was reserve bidder for <strong>PPL 2A50 (rank 3)</strong> and <strong>PPL 2A51 (rank 4)</strong>. A reserve bidder did not win the block. If Rainoil later operates a producing upstream asset, its gas and oil filings will enter the NUPRC tables and it will move into the operator gap chart.</p>
        <p class="source-line">Sources: NUPRC 2025 licensing round bidders (p.3); NUPRC 2025 Annual Report; Rainoil Limited company website.</p>
      </article>`;
  }

  function renderSources(d) {
    const list = $('#source-list');
    if (!list) return;
    list.innerHTML = (d.sources || []).map((s) => `
      <article class="source-card">
        <span class="mono-label">${esc(s.publisher)}</span>
        <h3>${esc(s.title)}</h3>
        <a href="${esc(s.url)}" target="_blank" rel="noopener">Open source file</a>
        <span class="mono-label">SHA-256 ${esc(String(s.sha256 || '').slice(0, 16))}… · ${Math.round((s.bytes || 0) / 1024)} KB</span>
      </article>`).join('');
  }

  /* 2025 monthly trend */
  function niceMax(value) {
    if (!value || value <= 0) return 1;
    const exp = Math.pow(10, Math.floor(Math.log10(value)));
    const frac = value / exp;
    const nice = frac <= 1 ? 1 : frac <= 2 ? 2 : frac <= 5 ? 5 : 10;
    return nice * exp * 1.1;
  }

  function lineChart(svg, rows, opts) {
    const W = 720, H = 320;
    const pad = { l: 50, r: 18, t: 18, b: 40 };
    if (!rows.length) { svg.innerHTML = ''; return []; }
    const vals = rows.map((r) => n(opts.get(r)) || 0);
    const maxValue = niceMax(Math.max(...vals, 0.1));
    const x = (i) => pad.l + (rows.length === 1 ? 0 : (i / (rows.length - 1)) * (W - pad.l - pad.r));
    const y = (v) => H - pad.b - (v / maxValue) * (H - pad.t - pad.b);
    const points = rows.map((r, i) => [x(i), y(n(opts.get(r)) || 0)]);
    const line = points.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join(' ');
    const base = H - pad.b;
    const area = 'M' + points[0][0].toFixed(1) + ' ' + base + ' ' + points.map((p) => 'L' + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join(' ') + ' L' + points[points.length - 1][0].toFixed(1) + ' ' + base + ' Z';
    let html = `<defs><linearGradient id="${opts.fillId}" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="${opts.color}" stop-opacity=".25"/><stop offset="100%" stop-color="${opts.color}" stop-opacity="0"/></linearGradient></defs>`;
    for (let i = 0; i <= 4; i += 1) {
      const v = maxValue * (i / 4);
      const yy = y(v);
      html += `<line x1="${pad.l}" y1="${yy.toFixed(1)}" x2="${W - pad.r}" y2="${yy.toFixed(1)}" stroke="rgba(214,233,226,.1)" stroke-width="1"/>`;
      html += `<text x="${pad.l - 8}" y="${(yy + 3).toFixed(1)}" text-anchor="end" fill="#80958f" font-family="monospace" font-size="10">${opts.tick(v)}</text>`;
    }
    const tickCount = rows.length > 20 ? 5 : 6;
    const tickIndexes = Array.from(new Set(Array.from({ length: tickCount }, (_, i) => Math.round((i * (rows.length - 1)) / (tickCount - 1)))));
    tickIndexes.forEach((idx) => {
      html += `<text x="${x(idx).toFixed(1)}" y="${H - 14}" text-anchor="${idx === 0 ? 'start' : (idx === rows.length - 1 ? 'end' : 'middle')}" fill="#80958f" font-family="monospace" font-size="9.5">${esc(opts.xlabel(rows[idx]))}</text>`;
    });
    html += `<path d="${area}" fill="url(#${opts.fillId})"/>`;
    html += `<path d="${line}" fill="none" stroke="${opts.color}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>`;
    points.forEach((p) => { html += `<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="2.2" fill="${opts.color}"/>`; });
    html += `<line class="line-guide" x1="0" y1="${pad.t}" x2="0" y2="${base}" stroke="rgba(237,244,239,.35)" stroke-width="1" stroke-dasharray="3 4" opacity="0"/>`;
    html += `<circle class="line-active" cx="0" cy="0" r="4.5" fill="${opts.color}" stroke="#0a1112" stroke-width="2" opacity="0"/>`;
    html += `<rect class="line-hit" x="${pad.l}" y="${pad.t}" width="${W - pad.l - pad.r}" height="${H - pad.t - pad.b}" fill="transparent"/>`;
    svg.innerHTML = html;
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    svg.setAttribute('tabindex', '0');
    return points;
  }

  const trendCfg = {
    gas_produced_bscf: { label: 'Gas produced', short: 'produced', unit: 'Bscf', digits: 1, color: '#ffb36b', get: (r) => r.gas_produced_bscf, tick: (v) => fmt(v, 0) },
    flared_bscf: { label: 'Gas flared', short: 'flared', unit: 'Bscf', digits: 2, color: '#ff9c95', get: (r) => r.flared_bscf, tick: (v) => fmt(v, 0) },
    pct_flared: { label: 'Share of gas flared', short: 'flared share', unit: '%', digits: 2, color: '#9ce6c6', get: (r) => r.pct_flared, tick: (v) => fmt(v, 1) + '%' }
  };

  function renderTrend(d) {
    const svg = $('#trend-svg');
    const rows = d.monthly_2025 || [];
    const cfg = trendCfg[state.trendMetric] || trendCfg.gas_produced_bscf;
    const readout = $('#trend-readout');
    if (!svg || !rows.length) return;
    const points = lineChart(svg, rows, {
      fillId: 'trendFill', color: cfg.color, get: cfg.get, tick: cfg.tick,
      xlabel: (r) => shortMonth(r.month)
    });
    const showIndex = (idx) => {
      const i = Math.max(0, Math.min(rows.length - 1, idx));
      const r = rows[i];
      const guide = svg.querySelector('.line-guide');
      const active = svg.querySelector('.line-active');
      if (guide) { guide.setAttribute('x1', points[i][0].toFixed(1)); guide.setAttribute('x2', points[i][0].toFixed(1)); guide.setAttribute('opacity', '.85'); }
      if (active) { active.setAttribute('cx', points[i][0].toFixed(1)); active.setAttribute('cy', points[i][1].toFixed(1)); active.setAttribute('opacity', '1'); }
      if (readout) readout.innerHTML = `<strong>${esc(r.month_name)} 2025:</strong> ${fmt(r.gas_produced_bscf, 1)} Bscf produced · ${fmt(r.flared_bscf, 2)} Bscf flared · ${fmt(r.pct_flared, 2)}% flared`;
    };
    const hit = svg.querySelector('.line-hit');
    if (hit) {
      const fromEvent = (event) => {
        const rect = svg.getBoundingClientRect();
        const px = ((event.clientX - rect.left) / rect.width) * 720;
        const ratio = (px - 50) / (720 - 50 - 18);
        return Math.round(ratio * (rows.length - 1));
      };
      hit.addEventListener('pointermove', (e) => showIndex(fromEvent(e)));
      hit.addEventListener('pointerdown', (e) => showIndex(fromEvent(e)));
    }
    let focusIndex = rows.length - 1;
    svg.onkeydown = (event) => {
      if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
        event.preventDefault();
        focusIndex = Math.max(0, Math.min(rows.length - 1, focusIndex + (event.key === 'ArrowRight' ? 1 : -1)));
        showIndex(focusIndex);
      }
    };
    showIndex(rows.length - 1);
  }

  function renderTracker(d) {
    const svg = $('#tracker-svg');
    const rows = (d.nigeria_flare_monthly || []).filter((r) => Number(r.year) >= 2024);
    const readout = $('#tracker-readout');
    const foot = $('#tracker-foot');
    if (!svg || !rows.length) return;
    const points = lineChart(svg, rows, {
      fillId: 'trackerFill', color: '#8ecbff', get: (r) => r.bcm, tick: (v) => fmt(v, 2),
      xlabel: (r) => shortMonth(r.month)
    });
    const last = rows[rows.length - 1];
    if (foot) foot.textContent = `Latest month: ${last.month} with ${fmt(last.bcm, 3)} bcm across ${last.reporting_states} reporting states. This state-level tracker is separate from the 2025 operator table.`;
    const showIndex = (idx) => {
      const i = Math.max(0, Math.min(rows.length - 1, idx));
      const r = rows[i];
      const guide = svg.querySelector('.line-guide');
      const active = svg.querySelector('.line-active');
      if (guide) { guide.setAttribute('x1', points[i][0].toFixed(1)); guide.setAttribute('x2', points[i][0].toFixed(1)); guide.setAttribute('opacity', '.85'); }
      if (active) { active.setAttribute('cx', points[i][0].toFixed(1)); active.setAttribute('cy', points[i][1].toFixed(1)); active.setAttribute('opacity', '1'); }
      if (readout) readout.innerHTML = `<strong>${esc(shortMonth(r.month))}:</strong> ${fmt(r.bcm, 3)} bcm flared across ${r.reporting_states} states`;
    };
    const hit = svg.querySelector('.line-hit');
    if (hit) {
      const fromEvent = (event) => {
        const rect = svg.getBoundingClientRect();
        const px = ((event.clientX - rect.left) / rect.width) * 720;
        const ratio = (px - 50) / (720 - 50 - 18);
        return Math.round(ratio * (rows.length - 1));
      };
      hit.addEventListener('pointermove', (e) => showIndex(fromEvent(e)));
      hit.addEventListener('pointerdown', (e) => showIndex(fromEvent(e)));
    }
    let focusIndex = rows.length - 1;
    svg.onkeydown = (event) => {
      if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
        event.preventDefault();
        focusIndex = Math.max(0, Math.min(rows.length - 1, focusIndex + (event.key === 'ArrowRight' ? 1 : -1)));
        showIndex(focusIndex);
      }
    };
    showIndex(rows.length - 1);
  }

  const metricCfg = {
    flared: { label: 'Gas flared', unit: 'Bscf', digits: 2, get: (r) => n(r.flared_mmscf) === null ? null : n(r.flared_mmscf) / 1000 },
    share: { label: 'Share of national flaring', unit: '%', digits: 1, get: (r) => n(r.share_of_national_flared_pct) },
    intensity: { label: 'Flare intensity', unit: 'm³/bbl', digits: 1, get: (r) => n(r.flare_intensity_m3_per_bbl) },
    pct: { label: 'Flared % of own gas', unit: '%', digits: 1, get: (r) => n(r.pct_of_own_gas_flared) },
    excess: { label: 'Excess above national average', unit: 'Bscf', digits: 1, get: (r) => n(r.excess_mmscf_above_national_avg) === null ? null : n(r.excess_mmscf_above_national_avg) / 1000 }
  };

  function groupRows(rows, group) {
    if (group === 'top15') return rows.filter((r) => r.in_gas_table && Number(r.rank_by_flared) <= 15);
    if (group === 'flaring') return rows.filter((r) => r.in_gas_table && n(r.flared_mmscf) > 0);
    if (group === 'both') return rows.filter((r) => r.in_gas_table && r.in_oil_table);
    if (group === 'oil') return rows.filter((r) => r.in_oil_table);
    if (group === 'zero') return rows.filter((r) => r.in_gas_table && n(r.flared_mmscf) === 0);
    return rows;
  }

  function renderBars(d) {
    const wrap = $('#operator-bars');
    const foot = $('#bars-foot');
    if (!wrap) return;
    const cfg = metricCfg[state.metric] || metricCfg.flared;
    const base = groupRows(d.operator_gap_2025 || [], state.group);
    const sorted = base.slice().sort((a, b) => {
      const av = cfg.get(a), bv = cfg.get(b);
      if (av === null && bv === null) return String(a.operator).localeCompare(String(b.operator));
      if (av === null) return 1;
      if (bv === null) return -1;
      return bv - av || String(a.operator).localeCompare(String(b.operator));
    });
    const shown = sorted.slice(0, 12);
    const max = Math.max(...shown.map((r) => cfg.get(r) || 0), 0.0001);
    wrap.innerHTML = shown.map((r, i) => {
      const value = cfg.get(r);
      const width = value === null ? 0 : Math.max(2, (value / max) * 100);
      const text = value === null ? 'No data' : fmt(value, cfg.digits) + ' ' + cfg.unit;
      const selected = r.operator_key === state.selected;
      return `<button type="button" class="rank-row${selected ? ' is-selected' : ''}" data-key="${esc(r.operator_key)}" aria-pressed="${selected}" aria-label="${esc(r.operator_key)}: ${esc(text)}">
        <span class="rank-num">${i + 1}</span>
        <span class="rank-main">
          <span class="rank-name"><strong>${esc(r.operator_key)}</strong><span>${esc(r.contract_type || (r.in_gas_table ? 'Gas' : 'Oil'))}</span></span>
          <span class="rank-track"><span class="rank-fill" style="width:${width.toFixed(1)}%"></span></span>
        </span>
        <span class="rank-val">${esc(text)}</span>
      </button>`;
    }).join('');
    wrap.querySelectorAll('.rank-row').forEach((btn) => {
      btn.addEventListener('click', () => selectOperator(btn.dataset.key, true));
    });
    if (foot) {
      const groupLabels = { top15: 'top 15 flarers', flaring: 'flaring gas companies', both: 'matched gas and oil companies', oil: 'oil producers', zero: 'zero-flaring gas companies' };
      foot.textContent = `Showing ${shown.length} of ${sorted.length} ${groupLabels[state.group] || 'companies'}, ranked by ${cfg.label.toLowerCase()}. Click a company row to open its record below.`;
    }
  }

  function operatorDetailHtml(r, d) {
    const avg = n(r.national_avg_intensity_m3_per_bbl) || n(d.summary.national_intensity_m3_per_bbl) || 10.39;
    const flaredB = n(r.flared_mmscf) === null ? null : n(r.flared_mmscf) / 1000;
    const gasB = n(r.gas_produced_mmscf) === null ? null : n(r.gas_produced_mmscf) / 1000;
    const oilM = n(r.oil_plus_condensate_bbl) === null ? null : n(r.oil_plus_condensate_bbl) / 1e6;
    let note = '';
    if (r.in_gas_table && r.in_oil_table && n(r.oil_plus_condensate_bbl) > 0 && n(r.flare_intensity_m3_per_bbl) !== null) {
      const atAvg = n(r.oil_plus_condensate_bbl) * avg / 28316.8466 / 1000;
      if (n(r.excess_mmscf_above_national_avg) > 0) {
        note = `At ${fmt(oilM, 2)} million barrels of oil and condensate, flaring at the national average of ${fmt(avg, 1)} m³/bbl would be <strong>${fmt(atAvg, 2)} Bscf</strong>. Reported flaring is <strong>${fmt(flaredB, 2)} Bscf</strong>. The excess is <strong>${fmt(flaredB - atAvg, 2)} Bscf</strong>.`;
      } else {
        note = `Its flare intensity of ${fmt(r.flare_intensity_m3_per_bbl, 1)} m³/bbl is below the national average of ${fmt(avg, 1)} m³/bbl. It adds no excess above the average benchmark.`;
      }
    } else if (r.in_gas_table && !r.in_oil_table) {
      note = 'No 2025 oil production appears for this company in NUPRC Table 12. I hold the intensity and excess fields open.';
    } else if (!r.in_gas_table && r.in_oil_table) {
      note = 'No 2025 gas row appears for this company in NUPRC Table 19. I hold flaring, intensity and share open.';
    } else if (n(r.flared_mmscf) === 0) {
      note = 'This company appears in the 2025 gas table with zero gas flared. It still has gas production and utilisation data.';
    }
    const sourceBits = [];
    if (r.gas_source_name) sourceBits.push(`${r.gas_source_name}, ${r.gas_source_page || 'Table 19'}`);
    if (r.oil_source_name) sourceBits.push(`${r.oil_source_name}, ${r.oil_source_page || 'Table 12'}`);
    return `<span class="mono-label">SELECTED COMPANY / 2025</span>
      <h3 class="detail-name">${esc(r.operator)}</h3>
      <p class="detail-sub">${esc(r.operator_key)} · ${esc(r.contract_type || 'contract type not published')} · ${r.in_gas_table && r.in_oil_table ? 'gas and oil tables' : (r.in_gas_table ? 'gas table only' : 'oil table only')} · rank ${esc(r.rank_by_flared)} by gas flared</p>
      <div class="detail-stats">
        <div class="detail-stat"><span>Gas flared</span><strong>${show(flaredB, 2, 'Bscf')}</strong></div>
        <div class="detail-stat"><span>Share of national</span><strong>${show(r.share_of_national_flared_pct, 1, '%')}</strong></div>
        <div class="detail-stat"><span>Oil + condensate</span><strong>${show(oilM, 2, 'M bbl')}</strong></div>
        <div class="detail-stat"><span>Gas produced</span><strong>${show(gasB, 2, 'Bscf')}</strong></div>
        <div class="detail-stat"><span>Flare intensity</span><strong>${show(r.flare_intensity_m3_per_bbl, 1, 'm³/bbl')}</strong></div>
        <div class="detail-stat"><span>Excess vs average</span><strong>${n(r.excess_mmscf_above_national_avg) === null ? missing : show(n(r.excess_mmscf_above_national_avg) / 1000, 2, 'Bscf')}</strong></div>
        <div class="detail-stat"><span>Flared % of own gas</span><strong>${show(r.pct_of_own_gas_flared, 2, '%')}</strong></div>
        <div class="detail-stat"><span>Gas utilised</span><strong>${n(r.gas_utilised_mmscf) === null ? missing : show(n(r.gas_utilised_mmscf) / 1000, 2, 'Bscf')}</strong></div>
      </div>
      <p class="detail-note">${note}</p>
      <p class="source-line">Sources: ${esc(sourceBits.join('; '))}.</p>`;
  }

  function renderDetail(d) {
    const el = $('#operator-detail');
    if (!el) return;
    const r = (d.operator_gap_2025 || []).find((row) => row.operator_key === state.selected) || (d.operator_gap_2025 || [])[0];
    if (!r) { el.innerHTML = ''; return; }
    el.innerHTML = operatorDetailHtml(r, d);
  }

  function renderScatter(d) {
    const svg = $('#gap-scatter');
    const readout = $('#scatter-readout');
    if (!svg) return;
    const rows = (d.operator_gap_2025 || []).filter((r) => r.in_oil_table && n(r.oil_plus_condensate_bbl) > 0 && n(r.flared_mmscf) > 0 && n(r.flare_intensity_m3_per_bbl) !== null);
    if (!rows.length) { svg.innerHTML = ''; return; }
    const W = 760, H = 400;
    const pad = { l: 58, r: 24, t: 22, b: 50 };
    const avg = n(d.summary.national_intensity_m3_per_bbl) || 10.39;
    const xMin = Math.log10(0.03), xMax = Math.log10(100);
    const yMax = 320;
    const x = (v) => pad.l + ((Math.log10(Math.max(v, 0.03)) - xMin) / (xMax - xMin)) * (W - pad.l - pad.r);
    const y = (v) => H - pad.b - (v / yMax) * (H - pad.t - pad.b);
    let html = '';
    [0, 100, 200, 300].forEach((v) => {
      const yy = y(v);
      html += `<line x1="${pad.l}" y1="${yy.toFixed(1)}" x2="${W - pad.r}" y2="${yy.toFixed(1)}" stroke="rgba(214,233,226,.1)" stroke-width="1"/>`;
      html += `<text x="${pad.l - 8}" y="${(yy + 3).toFixed(1)}" text-anchor="end" fill="#80958f" font-family="monospace" font-size="10">${v}</text>`;
    });
    [0.05, 0.1, 0.5, 1, 5, 10, 50].forEach((v) => {
      const xx = x(v);
      html += `<line x1="${xx.toFixed(1)}" y1="${pad.t}" x2="${xx.toFixed(1)}" y2="${H - pad.b}" stroke="rgba(214,233,226,.06)" stroke-width="1"/>`;
      html += `<text x="${xx.toFixed(1)}" y="${H - 28}" text-anchor="middle" fill="#80958f" font-family="monospace" font-size="9.5">${v}</text>`;
    });
    html += `<text x="${pad.l}" y="${H - 8}" fill="#80958f" font-family="monospace" font-size="9">Oil + condensate, million barrels (log scale)</text>`;
    html += `<text x="${pad.l}" y="${pad.t - 8}" fill="#80958f" font-family="monospace" font-size="9">Flare intensity, m³ per barrel</text>`;
    const avgY = y(avg);
    html += `<line x1="${pad.l}" y1="${avgY.toFixed(1)}" x2="${W - pad.r}" y2="${avgY.toFixed(1)}" stroke="#9ce6c6" stroke-width="1.2" stroke-dasharray="5 5" opacity=".8"/>`;
    html += `<text x="${W - pad.r}" y="${(avgY - 6).toFixed(1)}" text-anchor="end" fill="#9ce6c6" font-family="monospace" font-size="9">national average ${fmt(avg, 1)} m³/bbl</text>`;
    const drawn = rows.slice().sort((a, b) => n(b.flared_mmscf) - n(a.flared_mmscf));
    drawn.forEach((r) => {
      const cx = x(n(r.oil_plus_condensate_bbl) / 1e6);
      const cy = y(n(r.flare_intensity_m3_per_bbl));
      const radius = Math.min(18, 4 + Math.sqrt(n(r.flared_mmscf) / 1000) * 2.2);
      const excess = n(r.excess_mmscf_above_national_avg) > 0;
      const selected = r.operator_key === state.selected;
      html += `<g class="scatter-point${selected ? ' is-selected' : ''}" data-key="${esc(r.operator_key)}" tabindex="0" role="button" aria-label="${esc(r.operator_key)}: ${fmt(n(r.oil_plus_condensate_bbl) / 1e6, 2)} million barrels oil, ${fmt(n(r.flare_intensity_m3_per_bbl), 1)} m3 per barrel, ${fmt(n(r.flared_mmscf) / 1000, 2)} Bscf flared">
        <circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${Math.max(12, radius + 3).toFixed(1)}" fill="transparent"/>
        <circle class="scatter-dot" cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${radius.toFixed(1)}" fill="${excess ? '#ffb36b' : '#9ce6c6'}" fill-opacity=".72" stroke="rgba(10,17,18,.9)" stroke-width="1.2"/>
      </g>`;
    });
    const labelKeys = new Set(['NEPL', 'SEPNU', 'RENAISSANCE', 'CHEVRON', 'ANTAN', 'OANDO']);
    rows.filter((r) => labelKeys.has(r.operator_key)).forEach((r) => {
      const cx = x(n(r.oil_plus_condensate_bbl) / 1e6);
      const cy = y(n(r.flare_intensity_m3_per_bbl));
      const radius = Math.min(18, 4 + Math.sqrt(n(r.flared_mmscf) / 1000) * 2.2);
      const right = cx < W - 150;
      html += `<text class="scatter-label" x="${(right ? cx + radius + 5 : cx - radius - 5).toFixed(1)}" y="${(cy + 3).toFixed(1)}" text-anchor="${right ? 'start' : 'end'}">${esc(r.operator_key)}</text>`;
    });
    svg.innerHTML = html;
    svg.querySelectorAll('.scatter-point').forEach((g) => {
      const key = g.dataset.key;
      const r = rows.find((row) => row.operator_key === key);
      const showPoint = () => {
        if (!readout || !r) return;
        readout.innerHTML = `<strong>${esc(r.operator_key)}:</strong> ${fmt(n(r.oil_plus_condensate_bbl) / 1e6, 2)} M bbl oil · ${fmt(n(r.flare_intensity_m3_per_bbl), 1)} m³/bbl · ${fmt(n(r.flared_mmscf) / 1000, 2)} Bscf flared · ${fmt(n(r.excess_mmscf_above_national_avg) / 1000, 2)} Bscf above average`;
      };
      g.addEventListener('mouseenter', showPoint);
      g.addEventListener('focus', showPoint);
      g.addEventListener('click', () => selectOperator(key, true));
      g.addEventListener('keydown', (event) => {
        if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); selectOperator(key, true); }
      });
    });
  }

  function filterTableRows(rows) {
    const q = state.table.q.trim().toLowerCase();
    let list = rows.filter((r) => {
      const hay = `${r.operator_key} ${r.operator} ${r.contract_type || ''}`.toLowerCase();
      if (q && !hay.includes(q)) return false;
      if (state.table.filter === 'gas' && !r.in_gas_table) return false;
      if (state.table.filter === 'oil' && !r.in_oil_table) return false;
      if (state.table.filter === 'both' && !(r.in_gas_table && r.in_oil_table)) return false;
      if (state.table.filter === 'zero' && !(r.in_gas_table && n(r.flared_mmscf) === 0)) return false;
      return true;
    });
    const getters = {
      flared: (r) => n(r.flared_mmscf),
      share: (r) => n(r.share_of_national_flared_pct),
      intensity: (r) => n(r.flare_intensity_m3_per_bbl),
      excess: (r) => n(r.excess_mmscf_above_national_avg),
      pct: (r) => n(r.pct_of_own_gas_flared),
      oil: (r) => n(r.oil_plus_condensate_bbl)
    };
    const get = getters[state.table.sort] || getters.flared;
    list = list.slice().sort((a, b) => {
      const av = get(a), bv = get(b);
      if (av === null && bv === null) return String(a.operator).localeCompare(String(b.operator));
      if (av === null) return 1;
      if (bv === null) return -1;
      return bv - av || String(a.operator).localeCompare(String(b.operator));
    });
    return list;
  }

  function renderTable(d) {
    const tbody = $('#operator-tbody');
    const count = $('#table-count');
    const pageInfo = $('#page-info');
    const prev = $('#prev-page');
    const next = $('#next-page');
    if (!tbody) return;
    const all = filterTableRows(d.operator_gap_2025 || []);
    const pageSize = state.table.pageSize;
    const pages = Math.max(1, Math.ceil(all.length / pageSize));
    if (state.table.page > pages) state.table.page = pages;
    if (state.table.page < 1) state.table.page = 1;
    const start = (state.table.page - 1) * pageSize;
    const slice = all.slice(start, start + pageSize);
    tbody.innerHTML = slice.map((r) => {
      const selected = r.operator_key === state.selected;
      const tag = r.in_gas_table && r.in_oil_table ? 'Gas + oil' : (r.in_gas_table ? 'Gas only' : 'Oil only');
      return `<tr class="${selected ? 'is-selected' : ''}" data-key="${esc(r.operator_key)}" tabindex="0" role="button" aria-label="Select ${esc(r.operator)}">
        <td><strong>${esc(r.operator)}</strong><span>${esc(r.operator_key)} · ${esc(tag)}</span></td>
        <td data-label="Type">${esc(r.contract_type || '—')}</td>
        <td data-label="Oil + cond. (M bbl)">${n(r.oil_plus_condensate_bbl) === null ? missing : fmt(n(r.oil_plus_condensate_bbl) / 1e6, 2)}</td>
        <td data-label="Gas produced (Bscf)">${n(r.gas_produced_mmscf) === null ? missing : fmt(n(r.gas_produced_mmscf) / 1000, 2)}</td>
        <td data-label="Flared (Bscf)">${n(r.flared_mmscf) === null ? missing : fmt(n(r.flared_mmscf) / 1000, 2)}</td>
        <td data-label="Flared % own gas">${n(r.pct_of_own_gas_flared) === null ? missing : fmt(n(r.pct_of_own_gas_flared), 2) + '%'}</td>
        <td data-label="Intensity (m³/bbl)">${n(r.flare_intensity_m3_per_bbl) === null ? missing : fmt(n(r.flare_intensity_m3_per_bbl), 1)}</td>
        <td data-label="Excess vs avg (Bscf)">${n(r.excess_mmscf_above_national_avg) === null ? missing : fmt(n(r.excess_mmscf_above_national_avg) / 1000, 2)}</td>
        <td data-label="Share of national">${n(r.share_of_national_flared_pct) === null ? missing : fmt(n(r.share_of_national_flared_pct), 2) + '%'}</td>
      </tr>`;
    }).join('');
    if (count) count.textContent = all.length ? `Showing ${start + 1}–${Math.min(start + slice.length, all.length)} of ${all.length} records` : 'No records match';
    if (pageInfo) pageInfo.textContent = `Page ${state.table.page} of ${pages}`;
    if (prev) prev.disabled = state.table.page <= 1;
    if (next) next.disabled = state.table.page >= pages;
    tbody.querySelectorAll('tr').forEach((tr) => {
      tr.addEventListener('click', () => selectOperator(tr.dataset.key, true));
      tr.addEventListener('keydown', (event) => {
        if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); selectOperator(tr.dataset.key, true); }
      });
    });
  }

  function syncSelected() {
    ['#operator-bars .rank-row', '#gap-scatter .scatter-point', '#operator-tbody tr'].forEach((selector) => {
      $$(selector).forEach((el) => {
        const on = el.dataset.key === state.selected;
        el.classList.toggle('is-selected', on);
        if (el.hasAttribute('aria-pressed')) el.setAttribute('aria-pressed', String(on));
      });
    });
  }

  function selectOperator(key, announce) {
    if (!state.data) return;
    const r = (state.data.operator_gap_2025 || []).find((row) => row.operator_key === key);
    if (!r) return;
    state.selected = key;
    renderDetail(state.data);
    syncSelected();
    if (announce) toast(`${r.operator_key} selected`);
  }

  function renderAll(d) {
    renderSummary(d);
    renderRainoil(d);
    renderSources(d);
    renderTrend(d);
    renderTracker(d);
    renderBars(d);
    renderDetail(d);
    renderScatter(d);
    renderTable(d);
  }

  $$('#trend-metrics .chip').forEach((chip) => {
    chip.addEventListener('click', () => {
      state.trendMetric = chip.dataset.metric;
      $$('#trend-metrics .chip').forEach((c) => {
        const on = c === chip;
        c.classList.toggle('is-active', on);
        c.setAttribute('aria-pressed', String(on));
      });
      if (state.data) renderTrend(state.data);
      toast('Showing ' + (trendCfg[state.trendMetric]?.label || 'trend'));
    });
  });
  $$('#metric-chips .chip').forEach((chip) => {
    chip.addEventListener('click', () => {
      state.metric = chip.dataset.metric;
      $$('#metric-chips .chip').forEach((c) => {
        const on = c === chip;
        c.classList.toggle('is-active', on);
        c.setAttribute('aria-pressed', String(on));
      });
      if (state.data) renderBars(state.data);
      toast('Ranked by ' + (metricCfg[state.metric]?.label || 'metric'));
    });
  });
  const groupSelect = $('#operator-group');
  if (groupSelect) groupSelect.addEventListener('change', () => {
    state.group = groupSelect.value;
    if (state.data) renderBars(state.data);
    toast('Showing ' + groupSelect.options[groupSelect.selectedIndex].text);
  });
  const searchInput = $('#operator-search');
  if (searchInput) searchInput.addEventListener('input', () => {
    state.table.q = searchInput.value;
    state.table.page = 1;
    if (state.data) renderTable(state.data);
  });
  const filterSelect = $('#table-filter');
  if (filterSelect) filterSelect.addEventListener('change', () => {
    state.table.filter = filterSelect.value;
    state.table.page = 1;
    if (state.data) renderTable(state.data);
    toast('Filter: ' + filterSelect.options[filterSelect.selectedIndex].text);
  });
  const sortSelect = $('#table-sort');
  if (sortSelect) sortSelect.addEventListener('change', () => {
    state.table.sort = sortSelect.value;
    state.table.page = 1;
    if (state.data) renderTable(state.data);
    toast('Sorted by ' + sortSelect.options[sortSelect.selectedIndex].text);
  });
  const prevBtn = $('#prev-page');
  if (prevBtn) prevBtn.addEventListener('click', () => {
    if (state.table.page > 1 && state.data) { state.table.page -= 1; renderTable(state.data); toast('Page ' + state.table.page); }
  });
  const nextBtn = $('#next-page');
  if (nextBtn) nextBtn.addEventListener('click', () => {
    if (!state.data) return;
    const total = filterTableRows(state.data.operator_gap_2025 || []).length;
    const pages = Math.max(1, Math.ceil(total / state.table.pageSize));
    if (state.table.page < pages) { state.table.page += 1; renderTable(state.data); toast('Page ' + state.table.page); }
  });

  async function init() {
    try {
      const res = await fetch('data.json', { cache: 'no-store' });
      if (!res.ok) throw new Error('HTTP ' + res.status);
      state.data = await res.json();
      renderAll(state.data);
    } catch (err) {
      toast('Could not load data.json. Reload the page.');
      const bars = $('#operator-bars');
      if (bars) bars.innerHTML = '<p class="chart-foot">The data file could not load. Check your connection and reload.</p>';
    }
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
