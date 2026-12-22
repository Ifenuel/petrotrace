(function () {
  'use strict';

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const state = {
    data: null,
    metric: 'flared',
    group: 'top15',
    selected: 'NEPL',
    trendMetric: 'pct_flared',
    statePeriod: 'latest',
    compare: { a: 'NEPL', b: 'SEPNU', c: 'RENAISSANCE' },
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
  const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  const shortMonth = (month) => {
    const parts = String(month || '').split('-');
    return (MONTHS[Number(parts[1]) - 1] || '').slice(0, 3) + ' ' + String(parts[0] || '').slice(2);
  };
  const longMonth = (month) => {
    const parts = String(month || '').split('-');
    return (MONTHS[Number(parts[1]) - 1] || parts[1] || '') + ' ' + (parts[0] || '');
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
    window.addEventListener('resize', () => { if (window.innerWidth > 960 && !mobileMenu.hidden) setMenu(false); });
  }

  function setText(id, value) {
    const el = $('#' + id);
    if (el) el.textContent = value;
  }

  function renderSummary(d) {
    const s = d.summary;
    const rows = d.operator_gap_2025 || [];
    setText('hero-flared', fmt(s.flared_bscf, 2) + ' Bscf');
    setText('hero-pct', fmt(s.pct_flared, 2) + '%');
    setText('hero-nepl', fmt(s.nepl_flared_bscf, 2));
    setText('hero-nepl-share', fmt(s.nepl_share_pct, 1) + '%');
    setText('hero-nepl-own', fmt(s.nepl_pct_own_gas_flared, 2) + '%');
    setText('hero-top5', fmt(s.top5_share_pct, 1));
    setText('hero-excess', fmt(s.excess_bscf_above_national_avg, 1));
    const matched = n(s.matched_operators) ?? rows.filter((r) => r.in_gas_table && r.in_oil_table).length;
    const total = n(s.total_operators) ?? rows.length;
    setText('hero-coverage', matched);
    setText('hero-gas-only', n(s.gas_only_operators) ?? rows.filter((r) => r.in_gas_table && !r.in_oil_table).length);
    setText('hero-oil-only', n(s.oil_only_operators) ?? rows.filter((r) => r.in_oil_table && !r.in_gas_table).length);
    // coverage line has a suffix span, rebuild it carefully
    const coverage = $('#hero-coverage');
    if (coverage && coverage.parentElement) {
      coverage.parentElement.innerHTML = '<strong id="hero-coverage">' + esc(matched) + '</strong><span>of ' + esc(total) + '</span>';
    }
    setText('stat-gas', s.gas_companies);
    setText('stat-oil', s.oil_companies);
    setText('stat-both', matched);
    const trackerMonth = s.latest_tracker_month || s.latest_nigeria_flare_month || '';
    setText('stat-tracker', longMonth(trackerMonth).replace(/\s+\d{4}$/, '') + ' ' + String(trackerMonth).slice(0, 4));

    setText('f-nepl-flared', fmt(s.nepl_flared_bscf, 2) + ' Bscf');
    setText('f-nepl-share', fmt(s.nepl_share_pct, 1) + '%');
    setText('f-nepl-own', fmt(s.nepl_pct_own_gas_flared, 2) + '%');
    setText('f-nepl-intensity', fmt(s.nepl_intensity_m3_per_bbl, 1) + ' m³/bbl');
    setText('f-nat-intensity', fmt(s.national_intensity_m3_per_bbl, 1) + ' m³/bbl');
    setText('f-gas-growth', fmt(s.gas_production_growth_2024_2025_pct, 1) + '%');
    setText('f-flare-growth', fmt(s.flaring_growth_2024_2025_pct, 1) + '%');
    setText('f-pct-2024', fmt(s.pct_flared_2024, 2) + '%');
    setText('f-pct-2025', fmt(s.pct_flared, 2) + '%');
    setText('f-matched', esc(matched) + ' of ' + esc(total));
    setText('f-gas-only', n(s.gas_only_operators) ?? '');
    setText('f-oil-only', n(s.oil_only_operators) ?? '');

    const antan = rows.find((r) => r.operator_key === 'ANTAN');
    const gen = rows.find((r) => r.operator_key === 'GENERAL HYDRO');
    const sepnu = rows.find((r) => r.operator_key === 'SEPNU');
    if (antan) { setText('f-antan-pct', fmt(antan.pct_of_own_gas_flared, 2) + '%'); setText('f-antan-intensity', fmt(antan.flare_intensity_m3_per_bbl, 1) + ' m³/bbl'); }
    if (gen) setText('f-gen-pct', fmt(gen.pct_of_own_gas_flared, 2) + '%');
    if (sepnu) setText('f-sepnu-flared', fmt(sepnu.flared_mmscf / 1000, 2) + ' Bscf');

    setText('compare-gas', fmt(s.gas_produced_bscf, 1) + ' Bscf');
    setText('compare-flared', fmt(s.flared_bscf, 2) + ' Bscf');
    setText('compare-pct', fmt(s.pct_flared, 2) + '%');
    setText('compare-oil', fmt(s.oil_plus_condensate_bbl / 1e6, 1) + ' M bbl');
    setText('compare-gas-note', 'Up ' + fmt(s.gas_production_growth_2024_2025_pct, 1) + '% from 2024');
    setText('compare-flared-note', 'Up ' + fmt(s.flaring_growth_2024_2025_pct, 1) + '% from 2024');
    setText('compare-pct-note', 'Up from ' + fmt(s.pct_flared_2024, 2) + '% in 2024');
    setText('ctx-wb', fmt(s.world_bank_flare_2025_bcm, 2) + ' bcm');
    setText('ctx-neiti', fmt(s.neiti_flared_bscf_2024, 2) + ' Bscf');
    setText('ctx-excess', fmt(s.excess_bscf_above_national_avg, 1) + ' Bscf');
    const stamp = $('#generated-stamp');
    if (stamp && d.generated_at) stamp.textContent = 'Build: ' + d.generated_at.slice(0, 16).replace('T', ' ') + ' UTC';
  }

  function renderSources(d) {
    const list = $('#source-list');
    if (!list) return;
    list.innerHTML = (d.sources || []).map((s) => `
      <div class="source-row">
        <span class="publisher">${esc(s.publisher)}</span>
        <div><h3>${esc(s.title)}</h3><span class="hash">SHA-256 ${esc(String(s.sha256 || '').slice(0, 20))}... / ${Math.round((s.bytes || 0) / 1024)} KB</span></div>
        <a href="${esc(s.url)}" target="_blank" rel="noopener">Open source file</a>
      </div>`).join('');
  }

  /* Charts */
  function niceMax(value) {
    if (!value || value <= 0) return 1;
    const exp = Math.pow(10, Math.floor(Math.log10(value)));
    const frac = value / exp;
    const nice = frac <= 1 ? 1 : frac <= 2 ? 2 : frac <= 5 ? 5 : 10;
    return nice * exp;
  }
  function niceStep(raw) {
    const safe = raw > 0 ? raw : 1;
    const exp = Math.pow(10, Math.floor(Math.log10(safe)));
    const frac = safe / exp;
    const nice = frac <= 1 ? 1 : frac <= 2 ? 2 : frac <= 2.5 ? 2.5 : frac <= 5 ? 5 : 10;
    return nice * exp;
  }
  function makeDomain(values, fit) {
    const high = Math.max(...values, 0);
    if (!fit) {
      const max = niceMax(high || 1);
      return { min: 0, max, step: max / 4 };
    }
    let lo = Math.min(...values);
    let hi = Math.max(...values);
    if (lo === hi) { lo -= 1; hi += 1; }
    const range = hi - lo;
    const step = niceStep((range * 1.25) / 4);
    const min = Math.floor((lo - range * 0.06) / step) * step;
    const max = Math.ceil((hi + range * 0.06) / step) * step;
    return { min, max, step };
  }

  function lineChart(svg, rows, opts) {
    if (!svg || !rows.length) return [];
    const width = Math.max(300, Math.floor((svg.parentElement && svg.parentElement.clientWidth) || 720));
    const height = width < 520 ? 250 : 320;
    const pad = { l: width < 520 ? 42 : 54, r: 18, t: 28, b: 40 };
    const vals = rows.map((r) => n(opts.get(r)) ?? 0);
    const domain = makeDomain(vals, !!opts.fit);
    const plotW = width - pad.l - pad.r;
    const plotH = height - pad.t - pad.b;
    const x = (i) => pad.l + (rows.length === 1 ? 0 : (i / (rows.length - 1)) * plotW);
    const y = (v) => pad.t + plotH - ((v - domain.min) / (domain.max - domain.min || 1)) * plotH;
    const points = rows.map((r, i) => [x(i), y(vals[i])]);
    const line = points.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join(' ');
    const base = pad.t + plotH;
    const area = 'M' + points[0][0].toFixed(1) + ' ' + base + ' ' + points.map((p) => 'L' + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join(' ') + ' L' + points[points.length - 1][0].toFixed(1) + ' ' + base + ' Z';
    const fillId = opts.fillId;
    let html = `<defs><linearGradient id="${fillId}" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="${opts.color}" stop-opacity=".24"/><stop offset="100%" stop-color="${opts.color}" stop-opacity="0"/></linearGradient></defs>`;
    html += `<text x="${pad.l}" y="13" fill="#b5c4be" font-family="SFMono-Regular,Consolas,monospace" font-size="${width < 520 ? 10 : 10.5}">${esc(opts.axisTitle || '')}</text>`;
    const ticks = [];
    if (opts.fit) {
      for (let v = domain.min; v <= domain.max + domain.step * 0.001; v += domain.step) ticks.push(v);
    } else {
      for (let i = 0; i <= 4; i += 1) ticks.push(domain.min + (domain.max - domain.min) * (i / 4));
    }
    ticks.forEach((v) => {
      const yy = y(v);
      html += `<line x1="${pad.l}" y1="${yy.toFixed(1)}" x2="${width - pad.r}" y2="${yy.toFixed(1)}" stroke="rgba(221,235,229,.12)" stroke-width="1"/>`;
      html += `<text x="${pad.l - 8}" y="${(yy + 3.5).toFixed(1)}" text-anchor="end" fill="#b5c4be" font-family="SFMono-Regular,Consolas,monospace" font-size="${width < 520 ? 10 : 10.5}">${esc(opts.tick(v))}</text>`;
    });
    const tickCount = width < 480 ? 4 : 6;
    const tickIndexes = Array.from(new Set(Array.from({ length: tickCount }, (_, i) => Math.round((i * (rows.length - 1)) / (tickCount - 1)))));
    tickIndexes.forEach((idx) => {
      html += `<text x="${x(idx).toFixed(1)}" y="${height - 12}" text-anchor="${idx === 0 ? 'start' : (idx === rows.length - 1 ? 'end' : 'middle')}" fill="#b5c4be" font-family="SFMono-Regular,Consolas,monospace" font-size="${width < 520 ? 10 : 10.5}">${esc(opts.xlabel(rows[idx]))}</text>`;
    });
    html += `<path d="${area}" fill="url(#${fillId})"/>`;
    html += `<path d="${line}" fill="none" stroke="${opts.color}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>`;
    points.forEach((p) => { html += `<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="2.7" fill="${opts.color}"/>`; });
    html += `<line class="line-guide" x1="0" y1="${pad.t}" x2="0" y2="${base}" stroke="rgba(238,243,239,.38)" stroke-width="1" stroke-dasharray="3 4" opacity="0"/>`;
    html += `<circle class="line-active" cx="0" cy="0" r="4.8" fill="${opts.color}" stroke="#0b1112" stroke-width="2" opacity="0"/>`;
    html += `<rect class="line-hit" x="${pad.l}" y="${pad.t}" width="${plotW}" height="${plotH}" fill="transparent"/>`;
    svg.innerHTML = html;
    svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
    svg.setAttribute('tabindex', '0');
    if (opts.ariaLabel) svg.setAttribute('aria-label', opts.ariaLabel);
    return points;
  }

  function bindLine(svg, rows, points, readout, format) {
    let focusIndex = rows.length - 1;
    const showIndex = (idx) => {
      const i = Math.max(0, Math.min(rows.length - 1, idx));
      focusIndex = i;
      const r = rows[i];
      const guide = svg.querySelector('.line-guide');
      const active = svg.querySelector('.line-active');
      if (guide) { guide.setAttribute('x1', points[i][0].toFixed(1)); guide.setAttribute('x2', points[i][0].toFixed(1)); guide.setAttribute('opacity', '.9'); }
      if (active) { active.setAttribute('cx', points[i][0].toFixed(1)); active.setAttribute('cy', points[i][1].toFixed(1)); active.setAttribute('opacity', '1'); }
      if (readout) readout.innerHTML = format(r);
    };
    const hit = svg.querySelector('.line-hit');
    if (hit) {
      const fromEvent = (event) => {
        const rect = svg.getBoundingClientRect();
        const px = ((event.clientX - rect.left) / rect.width) * widthOf(svg);
        const plotLeft = Number(svg.querySelector('.line-hit').getAttribute('x'));
        const plotWidth = Number(svg.querySelector('.line-hit').getAttribute('width'));
        const ratio = (px - plotLeft) / plotWidth;
        return Math.round(ratio * (rows.length - 1));
      };
      hit.addEventListener('pointermove', (e) => showIndex(fromEvent(e)));
      hit.addEventListener('pointerdown', (e) => showIndex(fromEvent(e)));
    }
    svg.onkeydown = (event) => {
      if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
        event.preventDefault();
        focusIndex = Math.max(0, Math.min(rows.length - 1, focusIndex + (event.key === 'ArrowRight' ? 1 : -1)));
        showIndex(focusIndex);
      }
    };
    showIndex(rows.length - 1);
  }
  function widthOf(svg) {
    const vb = svg.getAttribute('viewBox') || '';
    const parts = vb.split(/\s+/);
    return Number(parts[2]) || 720;
  }

  const trendCfg = {
    pct_flared: { label: 'Flared share', unit: '%', digits: 2, color: '#ffb36b', fit: true, axisTitle: 'Share of gas flared (%)', get: (r) => r.pct_flared, tick: (v) => fmt(v, 1) + '%' },
    gas_produced_bscf: { label: 'Gas produced', unit: 'Bscf', digits: 1, color: '#99cfff', fit: false, axisTitle: 'Gas produced (Bscf)', get: (r) => r.gas_produced_bscf, tick: (v) => fmt(v, 0) },
    flared_bscf: { label: 'Gas flared', unit: 'Bscf', digits: 2, color: '#ff9c95', fit: false, axisTitle: 'Gas flared (Bscf)', get: (r) => r.flared_bscf, tick: (v) => fmt(v, 0) }
  };

  function renderTrend(d) {
    const svg = $('#trend-svg');
    const rows = d.monthly_2025 || [];
    const cfg = trendCfg[state.trendMetric] || trendCfg.pct_flared;
    const readout = $('#trend-readout');
    const foot = $('#trend-foot');
    if (!svg || !rows.length) return;
    const points = lineChart(svg, rows, {
      fillId: 'trendFill', color: cfg.color, get: cfg.get, tick: cfg.tick, fit: cfg.fit,
      axisTitle: cfg.axisTitle, xlabel: (r) => shortMonth(r.month),
      ariaLabel: 'Monthly ' + cfg.label.toLowerCase() + ' in Nigeria for 2025'
    });
    bindLine(svg, rows, points, readout, (r) => `<strong>${esc(r.month_name)} 2025:</strong> ${fmt(r.gas_produced_bscf, 1)} Bscf produced / ${fmt(r.flared_bscf, 2)} Bscf flared / ${fmt(r.pct_flared, 2)}% flared`);
    const first = rows[0];
    const last = rows[rows.length - 1];
    if (foot) {
      if (state.trendMetric === 'pct_flared') {
        foot.textContent = `Flared share moved from ${fmt(first.pct_flared, 2)}% in ${first.month_name} to ${fmt(last.pct_flared, 2)}% in ${last.month_name} 2025. NUPRC links the December rise to gas re-injection compressor issues on the Agbami FPSO after maintenance.`;
      } else if (state.trendMetric === 'gas_produced_bscf') {
        const vals = rows.map((r) => n(r.gas_produced_bscf)).filter((v) => v !== null);
        foot.textContent = `Monthly gas production ranged from ${fmt(Math.min(...vals), 1)} to ${fmt(Math.max(...vals), 1)} Bscf. Full-year gas produced was ${fmt(d.summary.gas_produced_bscf, 1)} Bscf.`;
      } else {
        const vals = rows.map((r) => n(r.flared_bscf)).filter((v) => v !== null);
        foot.textContent = `Monthly flared gas ranged from ${fmt(Math.min(...vals), 2)} to ${fmt(Math.max(...vals), 2)} Bscf. December 2025 was ${fmt(last.flared_bscf, 2)} Bscf.`;
      }
    }
  }

  function renderTracker(d) {
    const svg = $('#tracker-svg');
    const rows = (d.nigeria_flare_monthly || []).filter((r) => Number(r.year) >= 2024);
    const readout = $('#tracker-readout');
    const foot = $('#tracker-foot');
    if (!svg || !rows.length) return;
    const points = lineChart(svg, rows, {
      fillId: 'trackerFill', color: '#99cfff', get: (r) => r.bcm, tick: (v) => fmt(v, 2), fit: false,
      axisTitle: 'Flared gas (bcm)', xlabel: (r) => shortMonth(r.month),
      ariaLabel: 'Monthly state-level gas flared in Nigeria from January 2024 to May 2026'
    });
    bindLine(svg, rows, points, readout, (r) => `<strong>${esc(shortMonth(r.month))}:</strong> ${fmt(r.bcm, 3)} bcm flared across ${esc(r.reporting_states)} reporting states`);
    const last = rows[rows.length - 1];
    if (foot) foot.textContent = `Latest month: ${longMonth(last.month)} with ${fmt(last.bcm, 3)} bcm across ${last.reporting_states} reporting states. This state-level tracker is separate from the 2025 operator table and does not name an operator.`;
  }

  /* State flare ranking */
  const stateCfg = {
    latest: { label: 'Latest month', valueKey: 'latest_bcm', shareKey: 'latest_share_pct', changeKey: 'mom_pct', prevLabel: 'vs the previous month', rankKey: 'rank_latest', digits: 3 },
    last12: { label: 'Last 12 months', valueKey: 'last12_bcm', shareKey: 'last12_share_pct', changeKey: 'yoy_pct', prevLabel: 'vs the previous 12 months', rankKey: 'rank_last12', digits: 3 }
  };

  function renderStateRanking(d) {
    const box = $('#state-ranking-list');
    if (!box) return;
    const rows = (d.nigeria_flare_state_ranking || []).slice();
    if (!rows.length) { box.innerHTML = '<p class="chart-foot">State ranking data could not be loaded.</p>'; return; }
    const cfg = stateCfg[state.statePeriod] || stateCfg.latest;
    rows.sort((a, b) => Number(a[cfg.rankKey] || 99) - Number(b[cfg.rankKey] || 99));
    const max = Math.max(...rows.map((r) => n(r[cfg.valueKey]) || 0), 0.0001);
    box.innerHTML = rows.map((r, i) => {
      const value = n(r[cfg.valueKey]);
      const share = n(r[cfg.shareKey]);
      const change = n(r[cfg.changeKey]);
      const width = value === null ? 0 : Math.max(0, Math.min(100, (value / max) * 100));
      let changeText;
      if (change === null) changeText = 'no earlier record';
      else if (change === 0) changeText = 'flat ' + cfg.prevLabel;
      else changeText = (change > 0 ? 'up ' : 'down ') + fmt(Math.abs(change), 1) + '% ' + cfg.prevLabel;
      return `<div class="state-row${i < 3 ? ' is-top' : ''}">
        <span class="state-pos">${String(i + 1).padStart(2, '0')}</span>
        <span class="state-name"><span class="state-title">${esc(r.state)}</span><span class="state-meta">${share === null ? '' : fmt(share, 2) + '% of tracked flaring'} / ${esc(changeText)}</span></span>
        <span class="state-value">${value === null ? missing : fmt(value, cfg.digits) + '<small>bcm</small>'}</span>
        <span class="state-bar" aria-hidden="true"><span class="state-fill" style="width:${width.toFixed(1)}%"></span></span>
      </div>`;
    }).join('');
    const foot = $('#state-ranking-foot');
    if (foot) {
      const lead = rows[0];
      const top = rows.slice(0, 3);
      if (state.statePeriod === 'last12') {
        const topShare = top.reduce((sum, r) => sum + (n(r.last12_share_pct) || 0), 0);
        foot.textContent = `June 2025 to May 2026: ${lead.state} flared the most, ${fmt(lead.last12_bcm, 3)} bcm (${fmt(lead.last12_share_pct, 2)}% of tracked flaring). ${top.map((r) => r.state).join(', ')} together account for ${fmt(topShare, 1)}%.`;
      } else {
        const topShare = top.reduce((sum, r) => sum + (n(r.latest_share_pct) || 0), 0);
        foot.textContent = `${longMonth(lead.latest_month)}: ${lead.state} flared the most, ${fmt(lead.latest_bcm, 3)} bcm (${fmt(lead.latest_share_pct, 1)}% of tracked flaring across ${rows.length} reporting states). ${top.map((r) => r.state).join(', ')} account for ${fmt(topShare, 1)}%.`;
      }
    }
  }

  /* Operator ranking and profile */
  const metricCfg = {
    flared: { value: (r) => n(r.flared_mmscf) === null ? null : n(r.flared_mmscf) / 1000, label: 'Gas flared', title: 'gas flared', unit: 'Bscf', digits: 2 },
    share: { value: (r) => n(r.share_of_national_flared_pct), label: 'Share of national', title: 'share of national flaring', unit: '%', digits: 2 },
    intensity: { value: (r) => n(r.flare_intensity_m3_per_bbl), label: 'Intensity', title: 'flare intensity', unit: 'm³/bbl', digits: 1 },
    pct: { value: (r) => n(r.pct_of_own_gas_flared), label: 'Own gas flared', title: 'own gas flared', unit: '%', digits: 2 },
    excess: { value: (r) => n(r.excess_mmscf_above_national_avg) === null ? null : n(r.excess_mmscf_above_national_avg) / 1000, label: 'Excess vs average', title: 'excess above the national average', unit: 'Bscf', digits: 2 }
  };
  const groupCfg = {
    top15: { label: 'Top 15 flarers', filter: (r) => n(r.flared_mmscf) > 0 },
    flaring: { label: 'All flaring gas operators', filter: (r) => r.in_gas_table && n(r.flared_mmscf) > 0 },
    both: { label: 'Matched gas + oil', filter: (r) => r.in_gas_table && r.in_oil_table },
    oil: { label: 'All oil producers', filter: (r) => r.in_oil_table },
    zero: { label: 'Zero-flaring gas operators', filter: (r) => r.in_gas_table && n(r.flared_mmscf) === 0 }
  };

  function metricSorted(rows, metric) {
    const cfg = metricCfg[metric] || metricCfg.flared;
    return rows.map((r, index) => ({ r, value: cfg.value(r), index })).sort((a, b) => {
      const av = a.value === null ? -Infinity : a.value;
      const bv = b.value === null ? -Infinity : b.value;
      if (av === bv) return a.index - b.index;
      return bv - av;
    });
  }

  function renderBars(d) {
    const box = $('#operator-bars');
    if (!box) return;
    const cfg = metricCfg[state.metric] || metricCfg.flared;
    const group = groupCfg[state.group] || groupCfg.top15;
    let rows = (d.operator_gap_2025 || []).filter(group.filter);
    if (state.group === 'top15') {
      rows = metricSorted(rows, 'flared').slice(0, 15).map((x) => x.r);
    }
    rows = metricSorted(rows, state.metric).map((x) => x.r);
    const total = rows.length;
    const shown = rows.slice(0, 12);
    const max = Math.max(...shown.map((r) => cfg.value(r) || 0), 0.0001);
    const title = $('#rank-title');
    if (title) title.textContent = group.label + ' by ' + cfg.title;
    const note = $('#bars-note');
    if (note) note.textContent = cfg.unit;
    box.innerHTML = shown.map((r, i) => {
      const value = cfg.value(r);
      const width = value === null ? 0 : Math.max(0, Math.min(100, (value / max) * 100));
      const display = value === null ? '<small>Not published</small>' : fmt(value, cfg.digits) + '<small>' + esc(cfg.unit) + '</small>';
      const meta = (r.contract_type ? 'Contract ' + r.contract_type : '') + (r.in_gas_table && r.in_oil_table ? ' / gas and oil' : (r.in_gas_table ? ' / gas only' : ' / oil only'));
      const label = 'Open ' + r.operator_key + ' profile, ' + (value === null ? 'not published' : fmt(value, cfg.digits) + ' ' + cfg.unit);
      return `<a class="rank-row${r.operator_key === state.selected ? ' is-selected' : ''}" href="#operator-profile" data-key="${esc(r.operator_key)}" aria-label="${esc(label)}">
        <span class="rank-pos">${String(i + 1).padStart(2, '0')}</span>
        <span class="rank-company"><span class="rank-name">${esc(r.operator)}</span><span class="rank-meta">${esc(meta)}</span></span>
        <span class="rank-value">${display}</span>
        <span class="rank-bar" aria-hidden="true"><span class="rank-fill" style="width:${width.toFixed(1)}%"></span></span>
      </a>`;
    }).join('');
    const foot = $('#bars-foot');
    if (foot) {
      if (state.group === 'zero') {
        foot.textContent = total + ' gas-reporting ' + (total === 1 ? 'company reported' : 'companies reported') + ' zero flaring in 2025. Select a company to open its full record.';
      } else if (total > shown.length) {
        foot.textContent = 'Showing 12 of ' + total + ' companies in this set, ranked by ' + cfg.title + '. Select any company to open its 2025 record.';
      } else {
        foot.textContent = 'Showing all ' + total + ' ' + (total === 1 ? 'company' : 'companies') + ' in this set, ranked by ' + cfg.title + '. Select any company to open its 2025 record.';
      }
    }
  }

  function populateJump(d) {
    const select = $('#company-jump');
    if (!select) return;
    const rows = (d.operator_gap_2025 || []).slice().sort((a, b) => a.operator.localeCompare(b.operator));
    select.innerHTML = rows.map((r) => `<option value="${esc(r.operator_key)}">${esc(r.operator)} (${esc(r.operator_key)})</option>`).join('');
    select.value = state.selected;
  }

  function detailHtml(r, d) {
    const flared = n(r.flared_mmscf) === null ? null : n(r.flared_mmscf) / 1000;
    const produced = n(r.gas_produced_mmscf) === null ? null : n(r.gas_produced_mmscf) / 1000;
    const utilised = n(r.gas_utilised_mmscf) === null ? null : n(r.gas_utilised_mmscf) / 1000;
    const oilM = n(r.oil_plus_condensate_bbl) === null ? null : n(r.oil_plus_condensate_bbl) / 1e6;
    const excess = n(r.excess_mmscf_above_national_avg) === null ? null : n(r.excess_mmscf_above_national_avg) / 1000;
    const stat = (label, value, unit) => `<div class="profile-stat"><span>${esc(label)}</span><strong>${value === null ? missing : fmt(value, unit.digits) + '<small>' + esc(unit.label) + '</small>'}</strong></div>`;
    const isGas = !!r.in_gas_table;
    const isOil = !!r.in_oil_table;
    const kind = isGas && isOil ? 'Gas + oil reporter' : isGas ? 'Gas reporter' : 'Oil producer';
    const ranks = [];
    if (r.rank_by_flared) ranks.push('#' + r.rank_by_flared + ' by flared gas');
    if (r.rank_by_intensity) ranks.push('#' + r.rank_by_intensity + ' by intensity');
    let note;
    if (isGas && isOil && excess !== null && flared !== null && produced !== null && n(r.oil_plus_condensate_bbl) !== null) {
      const avg = n(r.national_avg_intensity_m3_per_bbl) ?? n(d.summary.national_intensity_m3_per_bbl);
      const benchmark = (n(r.oil_plus_condensate_bbl) * avg) / 28316.8466 / 1000;
      const diff = flared - benchmark;
      const direction = diff >= 0 ? 'above' : 'below';
      note = `It flared <strong>${fmt(r.pct_of_own_gas_flared, 2)}%</strong> of the gas it produced and <strong>${fmt(r.share_of_national_flared_pct, 2)}%</strong> of Nigeria's reported flaring. At the national average of <strong>${fmt(avg, 2)} m³/bbl</strong>, its 2025 oil and condensate volume would flare about <strong>${fmt(benchmark, 2)} Bscf</strong>. Reported flaring was <strong>${fmt(flared, 2)} Bscf</strong>, which is <strong>${fmt(Math.abs(diff), 2)} Bscf ${direction}</strong> that average benchmark.`;
    } else if (isGas && isOil && flared === 0) {
      note = `It reported <strong>zero gas flaring</strong> while producing <strong>${fmt(produced, 1)} Bscf</strong> of gas in 2025. It is one of the gas operators with no flared volume in Table 19.`;
    } else if (isGas && !isOil) {
      note = `It reported gas in NUPRC Table 19 but has <strong>no 2025 oil or condensate row</strong> in Table 12. Flare intensity and excess cannot be calculated from the public tables. ${flared !== null ? 'Reported flaring was <strong>' + fmt(flared, 2) + ' Bscf</strong>.' : ''}`;
    } else if (!isGas && isOil) {
      note = `It reported oil and condensate in NUPRC Table 12 but has <strong>no 2025 gas row</strong> in Table 19. Its flaring and gas metrics are not published in these tables, so a gap cannot be calculated.`;
    } else {
      note = 'No 2025 gas or oil volume is published for this company in the two NUPRC tables used here.';
    }
    let sourceText;
    if (isGas && isOil && r.gas_source_name && r.gas_source_name === r.oil_source_name) {
      sourceText = r.gas_source_name + ', ' + (r.gas_source_page || 'Table 19') + ' and ' + (r.oil_source_page || 'Table 12');
    } else {
      const parts = [];
      if (isGas) parts.push((r.gas_source_name || 'NUPRC gas table') + ' / ' + (r.gas_source_page || 'Table 19'));
      if (isOil) parts.push((r.oil_source_name || 'NUPRC oil table') + ' / ' + (r.oil_source_page || 'Table 12'));
      sourceText = parts.join(' / ');
    }
    const brief = 'mailto:awoyoemmanuel12@gmail.com?subject=' + encodeURIComponent('PetroTrace operator brief: ' + r.operator + ' (' + r.operator_key + ')');
    return `<p class="label">Selected company <span class="sep">/</span> 2025</p>
      <h3 class="profile-name">${esc(r.operator)}</h3>
      <p class="profile-meta">${esc(r.operator_key)} / contract ${esc(r.contract_type || 'not stated')} / ${esc(kind)}${ranks.length ? '<br>' + esc(ranks.join(' / ')) : ''}</p>
      <div class="profile-stats">
        ${stat('Gas flared', flared, { digits: 2, label: 'Bscf' })}
        ${stat('Share of national', isGas ? n(r.share_of_national_flared_pct) : null, { digits: 2, label: '%' })}
        ${stat('Oil + condensate', oilM, { digits: 2, label: 'M bbl' })}
        ${stat('Gas produced', produced, { digits: 1, label: 'Bscf' })}
        ${stat('Flare intensity', isGas ? n(r.flare_intensity_m3_per_bbl) : null, { digits: 1, label: 'm³/bbl' })}
        ${stat('Own gas flared', isGas ? n(r.pct_of_own_gas_flared) : null, { digits: 2, label: '%' })}
        ${stat('Excess vs average', isGas ? excess : null, { digits: 2, label: 'Bscf' })}
        ${stat('Gas utilised', isGas ? utilised : null, { digits: 1, label: 'Bscf' })}
      </div>
      <p class="profile-note">${note}</p>
      <p class="source-line">Source: ${esc(sourceText)}. <a href="#sources">See source files</a></p>
      <div class="profile-links"><a href="${brief}">Request a brief on ${esc(r.operator_key)}</a></div>`;
  }

  function renderDetail(d, key) {
    const box = $('#operator-detail');
    if (!box) return;
    const rows = d.operator_gap_2025 || [];
    const r = rows.find((x) => x.operator_key === key) || rows[0];
    if (!r) { box.innerHTML = '<p class="profile-note">No operator record is available.</p>'; return; }
    state.selected = r.operator_key;
    box.innerHTML = detailHtml(r, d);
    const jump = $('#company-jump');
    if (jump) jump.value = state.selected;
  }

  function syncSelected() {
    $$('#operator-bars .rank-row').forEach((el) => el.classList.toggle('is-selected', el.dataset.key === state.selected));
    $$('#operator-tbody tr').forEach((el) => el.classList.toggle('is-selected', el.dataset.key === state.selected));
  }

  function selectOperator(key, opts = {}) {
    if (!state.data) return;
    renderDetail(state.data, key);
    syncSelected();
    if (opts.announce !== false) toast(key + ' opened');
    if (opts.scroll && window.innerWidth <= 960) {
      const profile = $('#operator-profile');
      if (profile) {
        const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        profile.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'start' });
      }
    }
  }

  /* Side-by-side comparison */
  function populateCompare(d) {
    const rows = (d.operator_gap_2025 || []).slice().sort((a, b) => a.operator.localeCompare(b.operator));
    const opts = rows.map((r) => `<option value="${esc(r.operator_key)}">${esc(r.operator)} (${esc(r.operator_key)})</option>`).join('');
    [['compare-a', state.compare.a, false], ['compare-b', state.compare.b, false], ['compare-c', state.compare.c, true]].forEach(([id, value, allowNone]) => {
      const sel = $('#' + id);
      if (!sel) return;
      sel.innerHTML = (allowNone ? '<option value="">None</option>' : '') + opts;
      sel.value = value || '';
    });
  }

  function renderCompare(d) {
    const rows = d.operator_gap_2025 || [];
    const byKey = new Map(rows.map((r) => [r.operator_key, r]));
    const picks = ['a', 'b', 'c'].map((slot) => byKey.get(state.compare[slot])).filter(Boolean);
    const thead = $('#compare-head');
    const tbody = $('#compare-body');
    if (!thead || !tbody) return;
    if (!picks.length) {
      thead.innerHTML = '';
      tbody.innerHTML = '<tr><td>Choose an operator to compare.</td></tr>';
      return;
    }
    thead.innerHTML = '<tr><th scope="col"><span class="sr-only">Measure</span></th>' + picks.map((r) => {
      const kind = r.in_gas_table && r.in_oil_table ? 'Gas + oil' : (r.in_gas_table ? 'Gas only' : 'Oil only');
      return `<th scope="col">${esc(r.operator)}<span>${esc(r.operator_key)} / ${esc(kind)}</span></th>`;
    }).join('') + '</tr>';
    const scaled = (value, factor, digits, unit) => {
      const v = n(value);
      return v === null ? missing : fmt(v * factor, digits) + '<small>' + unit + '</small>';
    };
    const plain = (value, digits, unit) => {
      const v = n(value);
      return v === null ? missing : fmt(v, digits) + '<small>' + unit + '</small>';
    };
    const metricRows = [
      ['Gas produced', (r) => r.in_gas_table ? scaled(r.gas_produced_mmscf, 1 / 1000, 1, 'Bscf') : missing],
      ['Gas flared', (r) => r.in_gas_table ? scaled(r.flared_mmscf, 1 / 1000, 2, 'Bscf') : missing],
      ['Share of national flaring', (r) => r.in_gas_table ? plain(r.share_of_national_flared_pct, 2, '%') : missing],
      ['Flared % of own gas', (r) => r.in_gas_table ? plain(r.pct_of_own_gas_flared, 2, '%') : missing],
      ['Flare intensity', (r) => r.in_gas_table && r.in_oil_table ? plain(r.flare_intensity_m3_per_bbl, 1, 'm³/bbl') : missing],
      ['Excess vs national average', (r) => r.in_gas_table && r.in_oil_table ? scaled(r.excess_mmscf_above_national_avg, 1 / 1000, 2, 'Bscf') : missing],
      ['Oil + condensate', (r) => r.in_oil_table ? scaled(r.oil_plus_condensate_bbl, 1e-6, 2, 'M bbl') : missing],
      ['Rank by gas flared', (r) => r.rank_by_flared ? '#' + esc(r.rank_by_flared) : missing],
      ['Rank by flare intensity', (r) => r.rank_by_intensity ? '#' + esc(r.rank_by_intensity) : missing]
    ];
    tbody.innerHTML = metricRows.map(([label, fn]) => `<tr><th scope="row">${esc(label)}</th>${picks.map((r) => '<td>' + fn(r) + '</td>').join('')}</tr>`).join('');
  }

  /* Company register */
  const cell = (value, digits, suffix = '') => {
    const text = fmt(value, digits);
    return text === null ? missing : text + suffix;
  };
  function renderedTableRows(d) {
    const t = state.table;
    const q = t.q.trim().toLowerCase();
    let rows = (d.operator_gap_2025 || []).slice();
    if (q) rows = rows.filter((r) => (r.operator + ' ' + r.operator_key + ' ' + (r.contract_type || '')).toLowerCase().includes(q));
    if (t.filter === 'gas') rows = rows.filter((r) => r.in_gas_table);
    else if (t.filter === 'oil') rows = rows.filter((r) => r.in_oil_table);
    else if (t.filter === 'both') rows = rows.filter((r) => r.in_gas_table && r.in_oil_table);
    else if (t.filter === 'zero') rows = rows.filter((r) => r.in_gas_table && n(r.flared_mmscf) === 0);
    const sortKey = {
      flared: (r) => n(r.flared_mmscf),
      share: (r) => n(r.share_of_national_flared_pct),
      intensity: (r) => n(r.flare_intensity_m3_per_bbl),
      excess: (r) => n(r.excess_mmscf_above_national_avg),
      pct: (r) => n(r.pct_of_own_gas_flared),
      oil: (r) => n(r.oil_plus_condensate_bbl)
    }[t.sort] || ((r) => n(r.flared_mmscf));
    rows = rows.map((r, index) => ({ r, v: sortKey(r), index })).sort((a, b) => {
      const av = a.v === null ? -Infinity : a.v;
      const bv = b.v === null ? -Infinity : b.v;
      if (av === bv) return a.index - b.index;
      return bv - av;
    }).map((x) => x.r);
    return rows;
  }

  function renderTable() {
    const d = state.data;
    if (!d) return;
    const t = state.table;
    const rows = renderedTableRows(d);
    const pages = Math.max(1, Math.ceil(rows.length / t.pageSize));
    t.page = Math.max(1, Math.min(t.page, pages));
    const start = (t.page - 1) * t.pageSize;
    const pageRows = rows.slice(start, start + t.pageSize);
    const tbody = $('#operator-tbody');
    if (tbody) {
      tbody.innerHTML = pageRows.map((r) => {
        const isGas = r.in_gas_table;
        const isOil = r.in_oil_table;
        const kind = isGas && isOil ? 'Gas + oil' : isGas ? 'Gas only' : 'Oil only';
        const type = (r.contract_type ? r.contract_type + ' / ' : '') + kind;
        const oilM = n(r.oil_plus_condensate_bbl) === null ? null : n(r.oil_plus_condensate_bbl) / 1e6;
        const produced = n(r.gas_produced_mmscf) === null ? null : n(r.gas_produced_mmscf) / 1000;
        const flared = n(r.flared_mmscf) === null ? null : n(r.flared_mmscf) / 1000;
        const excess = n(r.excess_mmscf_above_national_avg) === null ? null : n(r.excess_mmscf_above_national_avg) / 1000;
        return `<tr class="${r.operator_key === state.selected ? 'is-selected' : ''}" data-key="${esc(r.operator_key)}">
          <td><a class="company-link" href="#operator-profile" data-key="${esc(r.operator_key)}">${esc(r.operator)}</a><span>${esc(r.operator_key)}</span></td>
          <td>${esc(type)}</td>
          <td>${isOil ? cell(oilM, 2) : missing}</td>
          <td>${isGas ? cell(produced, 1) : missing}</td>
          <td>${isGas ? cell(flared, 2) : missing}</td>
          <td>${isGas ? cell(n(r.pct_of_own_gas_flared), 2, '%') : missing}</td>
          <td>${isGas && isOil ? cell(n(r.flare_intensity_m3_per_bbl), 1) : missing}</td>
          <td>${isGas && isOil ? cell(excess, 2) : missing}</td>
          <td>${isGas ? cell(n(r.share_of_national_flared_pct), 2, '%') : missing}</td>
        </tr>`;
      }).join('');
    }
    const count = $('#table-count');
    if (count) count.textContent = rows.length ? 'Showing ' + (start + 1) + ' to ' + Math.min(start + t.pageSize, rows.length) + ' of ' + rows.length + ' records' : 'No records match';
    const pageInfo = $('#page-info');
    if (pageInfo) pageInfo.textContent = 'Page ' + t.page + ' of ' + pages;
    const prev = $('#prev-page');
    const next = $('#next-page');
    if (prev) prev.disabled = t.page <= 1;
    if (next) next.disabled = t.page >= pages;
  }

  function downloadCsv() {
    const d = state.data;
    if (!d) { toast('Data is still loading'); return; }
    const cols = [
      ['operator', 'Company'],
      ['operator_key', 'Operator key'],
      ['contract_type', 'Contract type'],
      ['oil_plus_condensate_bbl', 'Oil + condensate (bbl)'],
      ['gas_produced_mmscf', 'Gas produced (MMscf)'],
      ['gas_utilised_mmscf', 'Gas utilised (MMscf)'],
      ['flared_mmscf', 'Gas flared (MMscf)'],
      ['pct_of_own_gas_flared', 'Flared % of own gas'],
      ['flare_intensity_m3_per_bbl', 'Flare intensity (m3/bbl)'],
      ['excess_mmscf_above_national_avg', 'Excess above national avg (MMscf)'],
      ['share_of_national_flared_pct', 'Share of national flaring (%)'],
      ['in_gas_table', 'In gas table'],
      ['in_oil_table', 'In oil table'],
      ['gas_source_name', 'Gas source'],
      ['gas_source_page', 'Gas source page'],
      ['oil_source_name', 'Oil source'],
      ['oil_source_page', 'Oil source page']
    ];
    const csvCell = (v) => {
      if (v === null || v === undefined) return '';
      const s = String(v);
      return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
    };
    const csvValue = (r, key) => (key === 'in_gas_table' || key === 'in_oil_table') ? (r[key] ? 'Yes' : 'No') : r[key];
    const lines = [cols.map((c) => csvCell(c[1])).join(',')].concat((d.operator_gap_2025 || []).map((r) => cols.map((c) => csvCell(csvValue(r, c[0]))).join(',')));
    const blob = new Blob(['\ufeff' + lines.join('\n')], { type: 'text/csv;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'petrotrace-operator-gap-2025.csv';
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    toast('Raw CSV downloading');
  }

  function syncPressed(container, value, attr = 'metric') {
    if (!container) return;
    $$('button[data-' + attr + ']', container).forEach((btn) => {
      const on = btn.dataset[attr] === value;
      btn.classList.toggle('is-active', on);
      btn.setAttribute('aria-pressed', String(on));
    });
  }

  function bindEvents() {
    const barBox = $('#operator-bars');
    if (barBox) barBox.addEventListener('click', (event) => {
      const row = event.target.closest('.rank-row');
      if (!row) return;
      event.preventDefault();
      selectOperator(row.dataset.key, { scroll: true });
    });
    const tbody = $('#operator-tbody');
    if (tbody) tbody.addEventListener('click', (event) => {
      const link = event.target.closest('.company-link');
      if (!link) return;
      event.preventDefault();
      selectOperator(link.dataset.key, { scroll: true });
    });
    const jump = $('#company-jump');
    if (jump) jump.addEventListener('change', () => {
      selectOperator(jump.value, { scroll: false });
      toast(jump.value + ' opened');
    });
    const metricTabs = $('#metric-tabs');
    if (metricTabs) metricTabs.addEventListener('click', (event) => {
      const btn = event.target.closest('button[data-metric]');
      if (!btn || !state.data) return;
      state.metric = btn.dataset.metric;
      syncPressed(metricTabs, state.metric);
      renderBars(state.data);
      toast('Ranked by ' + (metricCfg[state.metric] || metricCfg.flared).title);
    });
    const group = $('#operator-group');
    if (group) group.addEventListener('change', () => {
      state.group = group.value;
      if (!state.data) return;
      renderBars(state.data);
      toast((groupCfg[state.group] || groupCfg.top15).label + ' shown');
    });
    const trendTabs = $('#trend-tabs');
    if (trendTabs) trendTabs.addEventListener('click', (event) => {
      const btn = event.target.closest('button[data-metric]');
      if (!btn || !state.data) return;
      state.trendMetric = btn.dataset.metric;
      syncPressed(trendTabs, state.trendMetric);
      renderTrend(state.data);
      toast((trendCfg[state.trendMetric] || trendCfg.pct_flared).label + ' trend shown');
    });
    const stateTabs = $('#state-tabs');
    if (stateTabs) stateTabs.addEventListener('click', (event) => {
      const btn = event.target.closest('button[data-period]');
      if (!btn || !state.data) return;
      state.statePeriod = btn.dataset.period;
      syncPressed(stateTabs, state.statePeriod, 'period');
      renderStateRanking(state.data);
      toast((stateCfg[state.statePeriod] || stateCfg.latest).label + ' ranking shown');
    });
    ['a', 'b', 'c'].forEach((slot) => {
      const sel = $('#compare-' + slot);
      if (!sel) return;
      sel.addEventListener('change', () => {
        const prev = state.compare[slot];
        const next = sel.value;
        if (next) {
          ['a', 'b', 'c'].forEach((other) => {
            if (other !== slot && state.compare[other] === next) state.compare[other] = prev;
          });
        }
        state.compare[slot] = next;
        if (!state.data) return;
        populateCompare(state.data);
        renderCompare(state.data);
        toast('Comparison updated');
      });
    });
    const search = $('#operator-search');
    if (search) search.addEventListener('input', () => {
      state.table.q = search.value;
      state.table.page = 1;
      renderTable();
    });
    const filter = $('#table-filter');
    if (filter) filter.addEventListener('change', () => {
      state.table.filter = filter.value;
      state.table.page = 1;
      renderTable();
      toast(filter.options[filter.selectedIndex].text + ' shown');
    });
    const sort = $('#table-sort');
    if (sort) sort.addEventListener('change', () => {
      state.table.sort = sort.value;
      state.table.page = 1;
      renderTable();
      toast(sort.options[sort.selectedIndex].text + ' applied');
    });
    const prev = $('#prev-page');
    if (prev) prev.addEventListener('click', () => {
      if (state.table.page <= 1) return;
      state.table.page -= 1;
      renderTable();
      toast('Page ' + state.table.page);
      const reg = $('#register');
      if (reg && window.innerWidth <= 760) reg.scrollIntoView({ block: 'start', behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
    });
    const next = $('#next-page');
    if (next) next.addEventListener('click', () => {
      const pages = Math.max(1, Math.ceil(renderedTableRows(state.data || { operator_gap_2025: [] }).length / state.table.pageSize));
      if (state.table.page >= pages) return;
      state.table.page += 1;
      renderTable();
      toast('Page ' + state.table.page);
      const reg = $('#register');
      if (reg && window.innerWidth <= 760) reg.scrollIntoView({ block: 'start', behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
    });
    const csv = $('#download-csv');
    if (csv) csv.addEventListener('click', (event) => {
      event.preventDefault();
      downloadCsv();
    });
    const report = $('#download-report');
    if (report) report.addEventListener('click', () => toast('Operator records PDF downloading'));
    const sheet = $('#download-sheet');
    if (sheet) sheet.addEventListener('click', () => toast('Branded records sheet downloading'));
  }

  // Redraw charts when a folded chart section opens, since hidden SVGs have no width.
  $$('details.fold').forEach((fold) => fold.addEventListener('toggle', () => {
    if (!fold.open || !state.data) return;
    renderTrend(state.data);
    renderTracker(state.data);
  }));

  let resizeTimer;
  window.addEventListener('resize', () => {
    if (!state.data) return;
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      renderTrend(state.data);
      renderTracker(state.data);
    }, 160);
  });

  bindEvents();
  fetch('./data.json')
    .then((res) => {
      if (!res.ok) throw new Error('Could not load data');
      return res.json();
    })
    .then((d) => {
      state.data = d;
      const rows = d.operator_gap_2025 || [];
      if (!rows.some((r) => r.operator_key === state.selected)) state.selected = rows[0] ? rows[0].operator_key : '';
      renderSummary(d);
      renderSources(d);
      populateJump(d);
      renderDetail(d, state.selected);
      renderBars(d);
      syncPressed($('#metric-tabs'), state.metric);
      syncPressed($('#trend-tabs'), state.trendMetric);
      renderTrend(d);
      renderTracker(d);
      renderStateRanking(d);
      populateCompare(d);
      renderCompare(d);
      syncPressed($('#state-tabs'), state.statePeriod, 'period');
      renderTable();
    })
    .catch(() => {
      const box = $('#operator-bars');
      if (box) box.innerHTML = '<p class="chart-foot">The dashboard data could not be loaded. Reload the page to try again.</p>';
      toast('Dashboard data could not be loaded');
    });
})();
