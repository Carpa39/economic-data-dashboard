/* Macroeconomic Data Monitor: front end.
 * Reads data/indicators.json, data/observations.json and data/update-status.json
 * (written by the GitHub Actions pipeline) and renders tables. No API keys and no
 * calls to external data providers happen in the browser. */
(() => {
  'use strict';

  // ------------------------------------------------------------ constants
  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const FREQ_ORDER = ['daily', 'weekly', 'monthly', 'quarterly'];
  const FREQ_LABEL = { daily: 'Daily', weekly: 'Weekly', monthly: 'Monthly', quarterly: 'Quarterly' };
  const REF_HEAD = { daily: 'Market date', weekly: 'Week ending', monthly: 'Reference period', quarterly: 'Reference quarter' };
  const COMP_KEYS = {
    daily: ['Prev.', '-1M', '-3M', '-1Y'],
    weekly: ['-1W', '-2W', '-3W', '-52W'],
    monthly: ['-1M', '-2M', '-3M', '-12M'],
    quarterly: ['-1Q', '-2Q', '-3Q'],
  };
  const COMP_HEAD = { 'Prev.': 'Prev. day' };
  const STATUS_TEXT = {
    new: 'New', current: 'Current', outstanding: 'Outstanding', stale: 'Stale',
    delayed_source: 'Delayed (FRED)', discontinued: 'Discontinued', config_error: 'Withheld',
    withheld_copyright: 'Withheld (copyright)',
    no_data: 'No data yet', licensed: 'Licensed', awaiting: 'Not integrated', unavailable: 'Unavailable',
  };
  const STATUS_TIP = {
    new: 'A new value, revision or release was recorded in the past 7 days.',
    current: 'Retrieved at the last run. No change since the previous release.',
    outstanding: 'A scheduled release date has passed but no new data are on FRED yet.',
    stale: 'The source could not be reached at the last run. The last verified value is shown.',
    delayed_source: 'The publisher requires FRED to delay this series. Publication and next-release dates are withheld.',
    discontinued: 'The publisher has discontinued this series.',
    config_error: 'Withheld: the series metadata no longer matches the registry. No value is shown until this is resolved.',
    no_data: 'No verified data retrieved yet.',
    withheld_copyright: 'FRED marks this series as copyrighted; publication is switched off in the registry.',
    licensed: 'Requires licensed data. Not displayed.',
    awaiting: 'Not yet integrated.',
    unavailable: 'No suitable public source identified.',
  };
  const NEW_WINDOW_DAYS = 7;
  const STALE_RUN_WARN_HOURS = 48;
  const COUNTRY_NAMES = { US: 'United States', UK: 'United Kingdom', EA: 'Euro area', CN: 'China' };

  const $ = (sel) => document.querySelector(sel);
  const state = {
    reg: null, obs: null, status: null,
    cat: 'all', country: 'US', q: '', showAll: false,
    sort: { key: null, dir: 1 },
    collapsed: new Set(),
  };

  // ------------------------------------------------------------- helpers
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  function fmtDate(iso) {
    if (!iso) return '';
    const [y, m, d] = iso.slice(0, 10).split('-').map(Number);
    return `${String(d).padStart(2, '0')} ${MONTHS[m - 1]} ${y}`;
  }
  function fmtPeriod(iso, freq) {
    if (!iso) return '';
    const [y, m] = iso.slice(0, 7).split('-').map(Number);
    if (freq === 'monthly') return `${MONTHS[m - 1]} ${y}`;
    if (freq === 'quarterly') return `Q${Math.floor((m - 1) / 3) + 1} ${y}`;
    return fmtDate(iso);
  }
  const nfCache = {};
  function fmtNum(v, dec) {
    if (v === null || v === undefined || !Number.isFinite(v)) return '';
    const k = String(dec);
    nfCache[k] = nfCache[k] || new Intl.NumberFormat('en-GB', { minimumFractionDigits: dec, maximumFractionDigits: dec });
    return nfCache[k].format(v).replace(/^-/, '−');
  }
  function rawNum(v, dec) { // for copy/CSV: plain numeric text, no grouping or symbols
    return (v === null || v === undefined || !Number.isFinite(v)) ? '' : v.toFixed(dec);
  }
  function fmtUK(ts) {
    if (!ts) return '';
    const d = new Date(ts);
    if (isNaN(d)) return '';
    const parts = new Intl.DateTimeFormat('en-GB', {
      timeZone: 'Europe/London', day: '2-digit', month: 'numeric', year: 'numeric',
      hour: '2-digit', minute: '2-digit', hourCycle: 'h23', timeZoneName: 'short',
    }).formatToParts(d).reduce((a, p) => { a[p.type] = p.value; return a; }, {});
    return `${parts.day} ${MONTHS[Number(parts.month) - 1]} ${parts.year}, ${parts.hour}:${parts.minute} ${parts.timeZoneName}`;
  }
  const daysSince = (iso) => (Date.now() - new Date(iso.length === 10 ? iso + 'T12:00:00Z' : iso).getTime()) / 864e5;

  function showMessage(html, persist) {
    const m = $('#message');
    m.innerHTML = html;
    m.hidden = false;
    if (!persist) setTimeout(() => { m.hidden = true; }, 6000);
  }

  // ---------------------------------------------------------------- data
  async function getJSON(path) {
    const r = await fetch(`${path}?v=${Date.now()}`, { cache: 'no-store' });
    if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
    return r.json();
  }

  async function load(isReload) {
    try {
      const [reg, obs, status] = await Promise.all([
        getJSON('data/indicators.json'),
        getJSON('data/observations.json').catch(() => ({ meta: {}, indicators: {} })),
        getJSON('data/update-status.json').catch(() => ({})),
      ]);
      state.reg = reg; state.obs = obs; state.status = status;
      $('#fixture-banner').hidden = !(obs.meta && obs.meta.test_fixture);
      buildControls();
      render();
      if (isReload) showMessage(`Dataset reloaded. Data files generated ${esc(fmtUK(obs.meta.generated_at)) || 'n/a'}.`);
    } catch (err) {
      $('#content').innerHTML = `<div class="empty"><h2>Could not load the data files</h2><p>${esc(err.message)}</p>
        <p>If you opened index.html directly from your computer, browsers block local file reads. Open the GitHub Pages address instead.</p></div>`;
    }
  }

  // -------------------------------------------------------------- model
  function rowFor(ind) {
    const e = (state.obs.indicators || {})[ind.id] || null;
    const runtime = ((state.status.indicators || {})[ind.id]) || null;
    let st;
    let detail = '';
    if (ind.status !== 'implemented') {
      st = ind.status;
    } else if (e) {
      st = e.status || 'current';
      detail = e.status_detail || '';
      if (st === 'current') {
        const pub = e.publication && e.publication.published_on;
        const recentRev = (e.revisions || []).some((r) => daysSince(r.detected) <= NEW_WINDOW_DAYS);
        if ((pub && daysSince(pub) <= NEW_WINDOW_DAYS) || recentRev) st = 'new';
      }
    } else {
      st = (runtime && runtime.status) || 'no_data';
      detail = (runtime && runtime.message) || '';
    }
    return { ind, e, st, detail };
  }

  function matches(ind) {
    if ((ind.country || 'US') !== state.country) return false;
    if (!state.showAll && ind.status !== 'implemented') return false;
    if (!state.q) return true;
    const hay = `${ind.name} ${ind.series_id || ''} ${ind.source || ''} ${ind.id}`.toLowerCase();
    return state.q.split(/\s+/).every((t) => hay.includes(t));
  }

  function sortRows(rows) {
    const { key, dir } = state.sort;
    if (!key) return rows;
    const val = (r) => {
      if (key === 'name') return r.ind.name.toLowerCase();
      if (!r.e) return null;
      if (key === 'ref') return r.e.latest && r.e.latest.date;
      if (key === 'pub') return r.e.publication && r.e.publication.published_on;
      if (key === 'next') return r.e.publication && r.e.publication.next_release;
      return null;
    };
    return rows.slice().sort((a, b) => {
      const va = val(a); const vb = val(b);
      if (va === vb) return 0;
      if (va === null || va === undefined) return 1; // blanks last
      if (vb === null || vb === undefined) return -1;
      return (va < vb ? -1 : 1) * dir;
    });
  }

  // ------------------------------------------------------------ controls
  function buildControls() {
    const countries = [...new Set(state.reg.indicators.map((i) => i.country || 'US'))];
    const sel = $('#country');
    sel.innerHTML = countries.map((c) => `<option value="${esc(c)}">${esc(COUNTRY_NAMES[c] || c)}</option>`).join('');
    sel.value = countries.includes(state.country) ? state.country : countries[0];
    state.country = sel.value;

    const nav = $('#cats');
    const tabs = [{ id: 'all', name: 'All indicators' }, ...state.reg.categories, { id: 'coverage', name: 'Coverage' }];
    nav.innerHTML = tabs.map((c) => `<button type="button" data-cat="${esc(c.id)}">${esc(c.name)}</button>`).join('');
    nav.querySelectorAll('button').forEach((b) => b.addEventListener('click', () => {
      state.cat = b.dataset.cat;
      history.replaceState(null, '', state.cat === 'all' ? location.pathname : `#${state.cat}`);
      render();
      $('#main').scrollTo(0, 0);
    }));
    renderRunInfo();
  }

  function renderRunInfo() {
    const s = state.status || {};
    const meta = state.obs.meta || {};
    const last = s.last_successful_run || meta.last_successful_run;
    const sum = s.summary || {};
    const bits = [];
    if (last) bits.push(`Last successful data collection: <b>${esc(fmtUK(last))}</b>`);
    else bits.push('No data collection has run yet');
    if (sum.implemented) {
      bits.push(`${sum.retrieved_ok} of ${sum.implemented} series retrieved`);
      if (sum.stale) bits.push(`${sum.stale} stale`);
      if (sum.config_error) bits.push(`${sum.config_error} withheld`);
      if (sum.outstanding) bits.push(`${sum.outstanding} outstanding`);
    }
    $('#run-info').innerHTML = bits.join(' &middot; ');
    if (last && (Date.now() - new Date(last).getTime()) / 36e5 > STALE_RUN_WARN_HOURS) {
      showMessage(`The last successful data collection was ${esc(fmtUK(last))}. Scheduled runs may have been paused by GitHub; see README, "Troubleshooting".`, true);
    }
  }

  // ------------------------------------------------------------- render
  function render() {
    document.querySelectorAll('#cats button').forEach((b) => b.classList.toggle('active', b.dataset.cat === state.cat));
    if (state.cat === 'coverage') { renderCoverage(); return; }
    const hasData = Object.keys(state.obs.indicators || {}).length > 0;
    const cats = state.reg.categories.filter((c) => state.cat === 'all' || c.id === state.cat);
    let html = '';
    if (!hasData && !state.showAll) {
      html += `<div class="empty"><h2>No data collected yet</h2>
        <p>The dashboard is installed but the data collection workflow has not completed a run. In GitHub, open
        <b>Actions &rsaquo; Update data &rsaquo; Run workflow</b>. When the run finishes (about 5 minutes), click <b>Reload data</b>.</p>
        <p>Tick <i>Show indicators not yet integrated</i> to view the full indicator catalogue.</p></div>`;
    }
    for (const cat of cats) {
      const rows = state.reg.indicators.filter((i) => i.category === cat.id && matches(i)).map(rowFor);
      if (!rows.length) continue;
      if (!hasData && !state.showAll) continue;
      const collapsed = state.collapsed.has(cat.id);
      html += `<section class="cat${collapsed ? ' collapsed' : ''}" data-cat="${esc(cat.id)}">
        <div class="cat-head"><h2 data-toggle="${esc(cat.id)}" title="Expand or collapse">${esc(cat.name)}</h2>
          <span class="count">${rows.length} indicator${rows.length === 1 ? '' : 's'}</span>
          <button class="small" type="button" data-copy-cat="${esc(cat.id)}" title="Copy every table in this category (tab-separated, for Excel)">Copy</button>
          <button class="small" type="button" data-csv-cat="${esc(cat.id)}" title="Download this category as CSV">CSV</button>
        </div><div class="tables">`;
      for (const f of FREQ_ORDER) {
        const fr = sortRows(rows.filter((r) => r.ind.frequency === f));
        if (!fr.length) continue;
        html += `<div class="tbl-head"><h3>${FREQ_LABEL[f]}</h3>
          <button class="small" type="button" data-copy="${esc(cat.id)}|${f}" title="Copy this table (tab-separated, for Excel)">Copy table</button></div>`;
        html += tableHTML(fr, f);
      }
      html += '</div></section>';
    }
    if (hasData && !html) html = '<div class="empty">No indicators match the current filters.</div>';
    $('#content').innerHTML = html;
  }

  function columns(f) {
    const cols = [
      { k: 'name', head: 'Indicator', sort: 'name', cls: 'l', w: 340 },
      { k: 'latest', head: 'Latest', w: 86 },
      { k: 'ref', head: REF_HEAD[f], sort: 'ref', w: 112 },
    ];
    if (f !== 'daily') {
      cols.push({ k: 'pub', head: 'Published on', sort: 'pub', w: 118 });
      cols.push({ k: 'next', head: 'Next release', sort: 'next', w: 104 });
    }
    COMP_KEYS[f].forEach((key) => cols.push({ k: `c:${key}`, head: COMP_HEAD[key] || key, w: 92 }));
    cols.push({ k: 'unit', head: 'Unit', cls: 'l', w: 92 });
    cols.push({ k: 'src', head: 'Source', cls: 'l', w: 210 });
    cols.push({ k: 'status', head: 'Status', cls: 'l', w: 118 });
    return cols;
  }

  function tableHTML(rows, f) {
    const cols = columns(f);
    const arrow = (c) => (c.sort && state.sort.key === c.sort ? `<span class="arrow">${state.sort.dir > 0 ? '▲' : '▼'}</span>` : '');
    let h = `<table class="data"><colgroup>${cols.map((c) => `<col style="width:${c.w}px">`).join('')}</colgroup><thead><tr>`;
    h += cols.map((c) => `<th class="${c.cls || ''}${c.sort ? ' sortable' : ''}"${c.sort ? ` data-sort="${c.sort}" title="Sort"` : ''}>${esc(c.head)}${arrow(c)}</th>`).join('');
    h += '</tr></thead><tbody>';
    for (const r of rows) h += rowHTML(r, cols, f);
    return h + '</tbody></table>';
  }

  function revisionFor(e, date) {
    return (e && e.revisions || []).find((x) => x.date === date);
  }

  function rowHTML(r, cols, f) {
    const { ind, e } = r;
    const dec = ind.decimals ?? 1;
    const inactive = !e;
    const cells = cols.map((c) => {
      switch (c.k) {
        case 'name': {
          const sid = ind.series_id ? `<span class="sid">${esc(ind.series_id)}</span>` : '';
          return `<td class="name l"><a data-detail="${esc(ind.id)}" title="Show definition and source details">${esc(ind.name)}</a>${sid}</td>`;
        }
        case 'latest': {
          if (!e) return '<td class="latest na">–</td>';
          const rev = revisionFor(e, e.latest.date);
          const nowcast = ind.nowcast ? '<span class="per">nowcast</span>' : '';
          return `<td class="latest">${fmtNum(e.latest.value, dec)}${rev ? revMark(rev, dec) : ''}${nowcast}</td>`;
        }
        case 'ref': return `<td class="date">${e ? esc(fmtPeriod(e.latest.date, f)) : ''}</td>`;
        case 'pub': {
          if (!e) return '<td></td>';
          const p = e.publication || {};
          if (!p.published_on) return '<td class="date na">Not available</td>';
          const stage = p.stage ? `<span class="stage">${esc(p.stage)}</span>` : '';
          return `<td class="date">${fmtDate(p.published_on)}${stage}</td>`;
        }
        case 'next': {
          if (!e) return '<td></td>';
          const p = e.publication || {};
          if (r.st === 'delayed_source') return '<td class="date na">Not available</td>';
          if (!p.next_release) return '<td class="date na">Not scheduled</td>';
          const dag = ind.next_release_caveat ? `<span class="rev" title="${esc(ind.next_release_caveat)}">†</span>` : '';
          return `<td class="date">${fmtDate(p.next_release)}${dag}</td>`;
        }
        case 'unit': return `<td class="unit l">${esc(ind.unit || '')}</td>`;
        case 'src': return `<td class="src l" title="${esc(ind.source || '')}"><a href="${esc(ind.source_url || '#')}" target="_blank" rel="noopener">${esc(ind.source || '')}</a></td>`;
        case 'status': return `<td class="l"><span class="st ${esc(r.st)}" title="${esc(r.detail || STATUS_TIP[r.st] || '')}">${esc(STATUS_TEXT[r.st] || r.st)}</span></td>`;
        default: {
          if (!e) return '<td></td>';
          const key = c.k.slice(2);
          const cell = (e.comparisons || []).find((x) => x.key === key);
          if (!cell) return '<td class="na"></td>';
          const label = cell.date ? fmtPeriod(cell.date, f) : (cell.target ? fmtPeriod(cell.target, f) : '');
          let tip = '';
          if ((f === 'daily' || f === 'weekly') && cell.target && cell.date && cell.target !== cell.date && key !== 'Prev.') {
            tip = ` title="Target ${fmtDate(cell.target)} had no observation; nearest earlier observation (${fmtDate(cell.date)}) used."`;
          }
          if (cell.value === null || cell.value === undefined) {
            return `<td class="na" title="No observation for this period">n/a<span class="per">${esc(label)}</span></td>`;
          }
          const rev = revisionFor(e, cell.date);
          return `<td${tip}>${fmtNum(cell.value, dec)}${rev ? revMark(rev, dec) : ''}<span class="per">${esc(label)}</span></td>`;
        }
      }
    });
    return `<tr${inactive ? ' class="inactive"' : ''}>${cells.join('')}</tr>`;
  }

  function revMark(rev, dec) {
    return `<span class="rev" title="Revised from ${esc(fmtNum(rev.old, dec))} (change recorded ${esc(fmtUK(rev.detected))})">r</span>`;
  }

  // ------------------------------------------------------------ coverage
  function renderCoverage() {
    const inds = state.reg.indicators.filter((i) => (i.country || 'US') === state.country)
      .filter((i) => !state.q || `${i.name} ${i.series_id || ''} ${i.source || ''}`.toLowerCase().includes(state.q));
    const count = (fn) => inds.filter(fn).length;
    const rows = inds.map(rowFor);
    const integ = { implemented: 'Implemented', awaiting: 'Awaiting integration', licensed: 'Requires licence', unavailable: 'Unavailable', discontinued: 'Discontinued' };
    let h = `<div class="coverage-summary">
      <span><b>${count((i) => i.status === 'implemented')}</b> implemented</span>
      <span><b>${rows.filter((r) => r.e && r.ind.status === 'implemented').length}</b> with verified data displayed</span>
      <span><b>${rows.filter((r) => r.st === 'config_error').length}</b> withheld (metadata mismatch)</span>
      <span><b>${count((i) => i.status === 'awaiting')}</b> awaiting integration</span>
      <span><b>${count((i) => i.status === 'licensed')}</b> require a licence</span>
      <span><b>${count((i) => i.status === 'unavailable')}</b> unavailable</span>
      <button class="small" type="button" id="cov-csv">Download coverage CSV</button></div>`;
    h += `<table class="data cov"><colgroup><col style="width:320px"><col style="width:190px"><col style="width:90px"><col style="width:150px"><col style="width:120px"><col style="width:200px"><col style="width:170px"><col style="width:520px"></colgroup>
      <thead><tr><th class="l">Indicator</th><th class="l">Category</th><th class="l">Frequency</th><th class="l">Integration</th><th class="l">Runtime status</th><th class="l">Source</th><th class="l">Series ID / endpoint</th><th class="l">Notes</th></tr></thead><tbody>`;
    const catName = Object.fromEntries(state.reg.categories.map((c) => [c.id, c.name]));
    for (const r of rows) {
      const i = r.ind;
      const sid = i.series_url ? `<a href="${esc(i.series_url)}" target="_blank" rel="noopener">${esc(i.series_id)}</a>` : esc(i.series_id || '');
      h += `<tr><td class="name l"><a data-detail="${esc(i.id)}">${esc(i.name)}</a></td><td>${esc(catName[i.category])}</td><td>${FREQ_LABEL[i.frequency]}</td>
        <td>${esc(integ[i.status] || i.status)}</td><td><span class="st ${esc(r.st)}" title="${esc(r.detail || '')}">${esc(STATUS_TEXT[r.st] || r.st)}</span></td>
        <td><a href="${esc(i.source_url || '#')}" target="_blank" rel="noopener">${esc(i.source || '')}</a></td><td>${sid}</td>
        <td class="notes">${esc([i.notes, r.detail].filter(Boolean).join(' '))}</td></tr>`;
    }
    h += '</tbody></table>';
    $('#content').innerHTML = h;
    $('#cov-csv').addEventListener('click', () => {
      const lines = [['Indicator', 'Category', 'Frequency', 'Integration', 'Runtime status', 'Source', 'Series ID', 'Notes']];
      rows.forEach((r) => lines.push([r.ind.name, catName[r.ind.category], FREQ_LABEL[r.ind.frequency], integ[r.ind.status] || r.ind.status,
        STATUS_TEXT[r.st] || r.st, r.ind.source, r.ind.series_id || '', [r.ind.notes, r.detail].filter(Boolean).join(' ')]));
      download('indicator-coverage.csv', toCSV(lines));
    });
  }

  // ------------------------------------------------------ copy / export
  function tableMatrix(rows, f) {
    const head = ['Indicator', 'Latest', REF_HEAD[f]];
    if (f !== 'daily') head.push('Published on', 'Release stage', 'Next release');
    COMP_KEYS[f].forEach((k) => head.push(COMP_HEAD[k] || k, `${COMP_HEAD[k] || k} period`));
    head.push('Unit', 'Source', 'Series ID', 'Status');
    const out = [head];
    for (const r of rows) {
      const { ind, e } = r;
      const dec = ind.decimals ?? 1;
      const p = (e && e.publication) || {};
      const line = [ind.name, e ? rawNum(e.latest.value, dec) : '', e ? fmtPeriod(e.latest.date, f) : ''];
      if (f !== 'daily') {
        line.push(e ? (p.published_on ? fmtDate(p.published_on) : 'Not available') : '', p.stage || '',
          e ? (p.next_release && r.st !== 'delayed_source' ? fmtDate(p.next_release) : (r.st === 'delayed_source' ? 'Not available' : 'Not scheduled')) : '');
      }
      COMP_KEYS[f].forEach((k) => {
        const c = e && (e.comparisons || []).find((x) => x.key === k);
        line.push(c ? rawNum(c.value, dec) : '', c ? fmtPeriod(c.date || c.target, f) : '');
      });
      line.push(ind.unit || '', ind.source || '', ind.series_id || '', STATUS_TEXT[r.st] || r.st);
      out.push(line);
    }
    return out;
  }

  const toTSV = (m) => m.map((row) => row.map((v) => String(v ?? '').replace(/[\t\r\n]+/g, ' ')).join('\t')).join('\r\n');
  const csvCell = (v) => { const s = String(v ?? ''); return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
  const toCSV = (m) => '﻿' + m.map((row) => row.map(csvCell).join(',')).join('\r\n');

  function flatMatrix(rows) {
    const head = ['Category', 'Indicator', 'Frequency', 'Latest', 'Reference period', 'Published on', 'Release stage', 'Next release'];
    for (let i = 1; i <= 4; i++) head.push(`Comparison ${i}`, `Comparison ${i} value`, `Comparison ${i} period`);
    head.push('Unit', 'Seasonal adjustment', 'Source', 'Series ID', 'Series URL', 'Status', 'Last retrieved (UK time)');
    const catName = Object.fromEntries(state.reg.categories.map((c) => [c.id, c.name]));
    const out = [head];
    for (const r of rows) {
      const { ind, e } = r;
      const f = ind.frequency;
      const dec = ind.decimals ?? 1;
      const p = (e && e.publication) || {};
      const line = [catName[ind.category], ind.name, FREQ_LABEL[f], e ? rawNum(e.latest.value, dec) : '', e ? fmtPeriod(e.latest.date, f) : '',
        p.published_on ? fmtDate(p.published_on) : (e && f !== 'daily' ? 'Not available' : ''), p.stage || '',
        p.next_release ? fmtDate(p.next_release) : (e && f !== 'daily' ? 'Not scheduled' : '')];
      for (let i = 0; i < 4; i++) {
        const k = COMP_KEYS[f][i];
        const c = k && e && (e.comparisons || []).find((x) => x.key === k);
        line.push(k ? (COMP_HEAD[k] || k) : '', c ? rawNum(c.value, dec) : '', c ? fmtPeriod(c.date || c.target, f) : '');
      }
      line.push(ind.unit || '', ind.seasonal_adjustment || '', ind.source || '', ind.series_id || '', ind.series_url || '',
        STATUS_TEXT[r.st] || r.st, e ? fmtUK(e.last_retrieved) : '');
      out.push(line);
    }
    return out;
  }

  function visibleRows(catId, freq) {
    return state.reg.indicators
      .filter((i) => (!catId || i.category === catId) && (!freq || i.frequency === freq) && matches(i))
      .map(rowFor)
      .sort((a, b) => FREQ_ORDER.indexOf(a.ind.frequency) - FREQ_ORDER.indexOf(b.ind.frequency));
  }

  async function copyText(text, what) {
    try {
      await navigator.clipboard.writeText(text);
    } catch (_) {
      const ta = document.createElement('textarea');
      ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.select();
      try { document.execCommand('copy'); } finally { ta.remove(); }
    }
    showMessage(`${esc(what)} copied. Paste into Excel with Ctrl+V (Cmd+V on Mac).`);
  }

  function download(name, text) {
    const blob = new Blob([text], { type: 'text/csv;charset=utf-8' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = name;
    document.body.appendChild(a); a.click();
    setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500);
  }
  const stamp = () => new Date().toISOString().slice(0, 10);

  // -------------------------------------------------------------- drawer
  function showDetails(id) {
    const ind = state.reg.indicators.find((i) => i.id === id);
    if (!ind) return;
    const r = rowFor(ind);
    const e = r.e;
    const dec = ind.decimals ?? 1;
    const f = ind.frequency;
    const p = (e && e.publication) || {};
    const rel = (e && e.release) || {};
    const sm = (e && e.source_meta) || {};
    const dl = (pairs) => `<dl>${pairs.filter(([, v]) => v !== undefined && v !== null && v !== '').map(([k, v]) => `<dt>${esc(k)}</dt><dd>${v}</dd>`).join('')}</dl>`;
    const link = (href, text) => `<a href="${esc(href)}" target="_blank" rel="noopener">${esc(text || href)}</a>`;
    $('#d-title').textContent = ind.name;
    let h = '';
    h += dl([
      ['Definition', esc(ind.definition || '')],
      ['Method', esc(ind.method || '')],
      ['Source', ind.source_url ? link(ind.source_url, ind.source) : esc(ind.source)],
      ['Series identifier', ind.series_url ? link(ind.series_url, ind.series_id) : esc(ind.series_id || '')],
      ['Source series title', esc(sm.title || '')],
      ['Source units', esc(sm.units || '')],
      ['Frequency', FREQ_LABEL[f]],
      ['Unit shown', esc(ind.unit || '')],
      ['Transformation', esc({ level: 'As published', pct_mom: '% change on previous month', pct_qoq: '% change on previous quarter (not annualised)', pct_yoy: '% change on same period a year earlier', diff: 'Change on previous period', sum_12m: 'Rolling 12-month sum' }[ind.transform] || '') + (ind.scale && ind.scale !== 1 ? esc(`, scaled ×${ind.scale}`) : '')],
      ['Seasonal adjustment', esc(ind.seasonal_adjustment || sm.seasonal_adjustment || '')],
      ['Integration', esc(ind.status)],
      ['Status', `<span class="st ${esc(r.st)}">${esc(STATUS_TEXT[r.st] || r.st)}</span> ${esc(r.detail || '')}`],
    ]);
    if (e) {
      h += '<h3>Latest observation</h3>';
      h += dl([
        ['Value', `${fmtNum(e.latest.value, dec)} ${esc(ind.unit || '')}`],
        ['Reference period', esc(fmtPeriod(e.latest.date, f))],
        ['Published on', p.published_on ? fmtDate(p.published_on) : (f === 'daily' ? 'Market date (no separate publication event)' : 'Not available')],
        ['Release stage', esc(p.stage || '')],
        ['First published', p.first_published && p.first_published !== p.published_on ? fmtDate(p.first_published) : ''],
        ['Value unchanged since', p.value_since && p.value_since !== p.published_on ? fmtDate(p.value_since) : ''],
        ['Next release', f === 'daily' ? '' : (p.next_release ? fmtDate(p.next_release) + (ind.next_release_caveat ? ` <span class="muted">(${esc(ind.next_release_caveat)})</span>` : '') : (r.st === 'delayed_source' ? 'Not available' : 'Not scheduled'))],
        ['Release', rel.name ? (rel.link ? link(rel.link, rel.name) : esc(rel.name)) : ''],
        ['Publication date method', esc(ind.publication_date_method || '')],
        ['Calendar source', esc(ind.calendar_method || '')],
        ['Source last updated', esc(sm.last_updated || '')],
        ['Copyright', e.copyright_notice ? 'FRED marks this series as copyrighted by its publisher. Check reuse terms before redistributing.' : ''],
        ['Last retrieved', esc(fmtUK(e.last_retrieved))],
      ]);
      (e.notes || []).forEach((n) => { h += `<div class="note">${esc(n)}</div>`; });
    }
    if (ind.notes) h += `<div class="note">${esc(ind.notes)}</div>`;
    if (e && (e.revisions || []).length) {
      h += '<h3>Recent revisions recorded</h3><table><thead><tr><th>Period</th><th>Previous</th><th>Revised</th><th>Recorded</th></tr></thead><tbody>';
      e.revisions.forEach((v) => { h += `<tr><td>${esc(fmtPeriod(v.date, f))}</td><td>${fmtNum(v.old, dec)}</td><td>${fmtNum(v.new, dec)}</td><td>${esc(fmtUK(v.detected))}</td></tr>`; });
      h += '</tbody></table>';
    }
    if (e) {
      h += `<div class="actions"><button type="button" id="d-csv">CSV: recent observations</button>
        <a class="btn" href="data/series/${encodeURIComponent(ind.id)}.csv" download="${esc(ind.id)}-full-history.csv">CSV: full history</a></div>`;
      const recent = (e.recent || []).slice(-36).reverse();
      h += `<h3>Recent observations (${esc(ind.unit || '')})</h3><table><thead><tr><th>${esc(REF_HEAD[f])}</th><th>Value</th></tr></thead><tbody>`;
      recent.forEach(([d, v]) => { h += `<tr><td>${esc(fmtPeriod(d, f))}</td><td>${fmtNum(v, dec)}</td></tr>`; });
      h += '</tbody></table>';
    }
    $('#d-body').innerHTML = h;
    $('#drawer').hidden = false;
    const btn = $('#d-csv');
    if (btn) btn.addEventListener('click', () => {
      const m = [['Indicator', 'Reference period', 'Date', 'Value', 'Unit', 'Source', 'Series ID']];
      (e.recent || []).forEach(([d, v]) => m.push([ind.name, fmtPeriod(d, f), fmtDate(d), rawNum(v, dec), ind.unit, ind.source, ind.series_id]));
      download(`${ind.id}-${stamp()}.csv`, toCSV(m));
    });
  }

  // -------------------------------------------------------------- events
  function bind() {
    $('#search').addEventListener('input', (ev) => { state.q = ev.target.value.trim().toLowerCase(); render(); });
    $('#country').addEventListener('change', (ev) => { state.country = ev.target.value; render(); });
    $('#show-all').addEventListener('change', (ev) => { state.showAll = ev.target.checked; render(); });
    $('#btn-reload').addEventListener('click', () => load(true));
    $('#btn-expand').addEventListener('click', () => { state.collapsed.clear(); render(); });
    $('#btn-collapse').addEventListener('click', () => { state.reg.categories.forEach((c) => state.collapsed.add(c.id)); render(); });
    $('#btn-csv-all').addEventListener('click', () => download(`economic-data-${stamp()}.csv`, toCSV(flatMatrix(visibleRows()))));
    $('#d-close').addEventListener('click', () => { $('#drawer').hidden = true; });
    document.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape') $('#drawer').hidden = true;
      if (ev.key === '/' && document.activeElement !== $('#search')) { ev.preventDefault(); $('#search').focus(); }
    });
    $('#content').addEventListener('click', (ev) => {
      const t = ev.target.closest('[data-detail],[data-toggle],[data-sort],[data-copy],[data-copy-cat],[data-csv-cat]');
      if (!t) return;
      if (t.dataset.detail) { showDetails(t.dataset.detail); return; }
      if (t.dataset.toggle) {
        const id = t.dataset.toggle;
        if (state.collapsed.has(id)) state.collapsed.delete(id); else state.collapsed.add(id);
        t.closest('section').classList.toggle('collapsed');
        return;
      }
      if (t.dataset.sort) {
        const k = t.dataset.sort;
        state.sort = state.sort.key === k ? { key: k, dir: -state.sort.dir } : { key: k, dir: k === 'name' ? 1 : -1 };
        render();
        return;
      }
      if (t.dataset.copy) {
        const [cat, f] = t.dataset.copy.split('|');
        copyText(toTSV(tableMatrix(sortRows(visibleRows(cat, f)), f)), 'Table');
        return;
      }
      if (t.dataset.copyCat) {
        const cat = t.dataset.copyCat;
        const blocks = FREQ_ORDER.map((f) => {
          const rows = sortRows(visibleRows(cat, f));
          return rows.length ? `${FREQ_LABEL[f]}\r\n${toTSV(tableMatrix(rows, f))}` : '';
        }).filter(Boolean);
        copyText(blocks.join('\r\n\r\n'), 'Category');
        return;
      }
      if (t.dataset.csvCat) {
        download(`economic-data-${t.dataset.csvCat}-${stamp()}.csv`, toCSV(flatMatrix(visibleRows(t.dataset.csvCat))));
      }
    });
  }

  // ---------------------------------------------------------------- init
  const hash = location.hash.replace('#', '');
  if (hash) state.cat = hash;
  bind();
  load(false);
})();
