// Shared plumbing for every PWHL page: header + section nav + team-logo
// strip, theme switching, the JSON loader, the season picker and the
// Chart.js helpers. Page-specific rendering lives in pwhl-sections.js (the
// dashboard sections) or in the page itself (team.html, player.html).
// Load order: Chart.js, pwhl-teams.js, pwhl-core.js, [pwhl-sections.js].

const DATA_BASE = 'data/json/';
// Data globals, filled by PWHL.load(). Pages only fetch what they use.
let META = null, STANDINGS = null, LEADERS = null, GAMES = null, SHOTMAP = null,
    EVENTS = null, BRACKET = null, TXN = null, AWARDS = null,
    ELO = null, GOALIES = null, RAPSHEET = null, ROSTERS = null, LINES = null, PINDEX = null,
    MOVEMENT = null, TEAM_SHOTS = null, OVERVIEW = null, TEAM_AWARDS = null, TEAM_PLAYERS = null, TEASERS = null, QUIZ = null;
const CHARTS = [];
let currentSeasonId = null;

function cssVar(name){ return getComputedStyle(document.documentElement).getPropertyValue(name).trim(); }
function fmt(n){ return n == null || isNaN(n) ? '—' : Number(n).toLocaleString(); }
function esc(s){ return (s == null ? '' : String(s)).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
const plLink = (id, name, season = currentSeasonId) => id ? `<a class="pl-link" href="${playerHref(id, season)}">${esc(name)}</a>` : esc(name);
const teamDot = code => `<span class="team-dot" style="background:${teamColor(code)}"></span>`;
const teamHref = (code, season = currentSeasonId) => 'team.html?code=' + encodeURIComponent(code) + (season ? '&season=' + encodeURIComponent(season) : '');
const gameHref = id => 'game.html?id=' + encodeURIComponent(id);
const teamLink = (code, label) => code ? `<a class="pl-link" href="${teamHref(code)}">${esc(label || code)}</a>` : esc(label || '');
const seasonName = sid => ((META && META.seasons.find(s => s.season_id === sid)) || {}).name || ('Season ' + sid);

const PWHL = {};

PWHL.updateUrl = function (values) {
  const url = new URL(location.href);
  Object.entries(values).forEach(([key, value]) => {
    if (value == null || value === '') url.searchParams.delete(key);
    else url.searchParams.set(key, value);
  });
  history.replaceState(null, '', url);
};
PWHL.rememberSeason = function (season) {
  currentSeasonId = season;
  try { localStorage.setItem('pwhl-season', season); } catch (e) {}
  PWHL.updateUrl({ season });
  document.querySelectorAll('.pwhl-nav a, #logo-strip a').forEach(link => {
    const target = new URL(link.href); target.searchParams.set('season', season); link.href = target.href;
  });
};
PWHL.normaliseSearch = value => String(value || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '')
  .toLowerCase().replace(/[’']/g, '').replace(/[-–—]/g, ' ').replace(/\s+/g, ' ').trim();

PWHL.showError = function (target, message = "Couldn't load this page. Check your connection and try again.") {
  if (!target) return;
  target.hidden = false;
  target.style.display = 'block';
  target.setAttribute('role', 'alert');
  target.innerHTML = `<span>${esc(message)}</span> <button type="button" class="tab-btn" data-pwhl-retry>Try again</button>`;
};
document.addEventListener('click', event => {
  if (event.target.closest('[data-pwhl-retry]')) location.reload();
});

// Keep image placeholders local so unavailable upstream media never leaves gaps.
PWHL.IMAGE_FALLBACK = 'assets/pwhl-logo.svg';
PWHL.image = function (url, className = '', alt = '', lazy = true) {
  const missing = !url;
  return `<img data-pwhl-image${missing ? ' data-pwhl-fallback="true"' : ''} class="${esc(className)}${missing ? ' pwhl-image-fallback' : ''}" src="${esc(url || PWHL.IMAGE_FALLBACK)}" alt="${esc(alt)}"${lazy ? ' loading="lazy"' : ''}>`;
};
PWHL.svgImage = function (url, attributes = {}) {
  const image = document.createElementNS('http://www.w3.org/2000/svg', 'image');
  Object.entries(attributes).forEach(([key, value]) => image.setAttribute(key, value));
  image.setAttribute('data-pwhl-image', '');
  image.setAttribute('href', url || PWHL.IMAGE_FALLBACK);
  if (!url) image.setAttribute('data-pwhl-fallback', 'true');
  return image;
};
// Image error events do not bubble; capture also covers dynamically rendered SVGs.
document.addEventListener('error', event => {
  const image = event.target;
  if (!(image instanceof Element) || !image.hasAttribute('data-pwhl-image')
      || image.hasAttribute('data-pwhl-fallback')) return;
  image.setAttribute('data-pwhl-fallback', 'true');
  image.classList.add('pwhl-image-fallback');
  image.removeAttribute('srcset');
  image.setAttribute(image.localName === 'image' ? 'href' : 'src', PWHL.IMAGE_FALLBACK);
}, true);

// ---------------------------------------------------------------- header
PWHL.PAGES = [
  ['home', 'pwhl.html', 'Home'],
  ['quiz', 'quiz.html', 'Daily quiz'],
  ['guide', 'guide.html', 'New fan guide'],
  ['teams', 'teams.html', 'Teams'],
  ['players', 'players.html', 'Players'],
  ['superlatives', 'superlatives.html', 'Superlatives'],
  ['movement', 'movement.html', 'Movement'],
  ['travel', 'travel.html', 'Travel'],
  ['recap', 'recap.html', 'Season replay'],
  ['origins', 'origins.html', 'Player origins'],
  ['method', 'methodology.html', 'How it works'],
];
// On phones the page and team rows scroll sideways; bring the active item into view.
PWHL.revealActive = function (row) {
  const item = row && row.querySelector('a.active');
  if (item) row.scrollLeft += item.getBoundingClientRect().left - row.getBoundingClientRect().left - (row.clientWidth - item.offsetWidth) / 2;
};

// Writes the site top bar, the PWHL page links, and the bar with the season
// control and team logos (both filled later) into #pwhl-header. Call it from an
// inline script right after the placeholder so the theme switch (which looks
// for #theme-toggle on DOMContentLoaded) finds its button.
PWHL.header = function (active) {
  const el = document.getElementById('pwhl-header');
  el.innerHTML = `
    <header class="topbar">
      <a href="../index.html" class="brand">
        <span class="brand-logo"><img src="../assets/img/avatar.png" alt=""></span>
        <span>Ottawa Visuals<small>data, charted simply</small></span>
      </a>
      <nav>
        <a href="pwhl.html" class="active">PWHL</a>
      </nav>
      <span class="data-through" id="data-through"></span>
      <span class="spacer"></span>
      <button class="icon-btn" id="theme-toggle" title="Toggle theme" aria-label="Toggle theme"></button>
    </header>
    <div class="pwhl-bar">
    <nav class="pwhl-nav" aria-label="PWHL pages">
      ${PWHL.PAGES.map(([k, href, label]) => `<a href="${href}"${k === active ? ' class="active" aria-current="page"' : ''}>${label}</a>`).join('')}
    </nav>
    <div class="pwhl-tools">
      <div class="season-bar" id="season-bar" role="group" aria-label="Season" hidden></div>
      <nav class="logo-strip" id="logo-strip" aria-label="Team pages"></nav>
    </div>
    </div>`;
  const nav = el.querySelector('.pwhl-nav');
  PWHL.revealActive(nav);
  window.addEventListener('load', () => PWHL.revealActive(nav));
  // Inside the homepage iframe the site bar is redundant.
  if (window.self !== window.top) el.querySelector('.topbar').style.display = 'none';
  const t = document.getElementById('theme-toggle');
  t.addEventListener('click', () => setTheme(document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark'));
};

// Fills the logo strip (current league teams) and the data dates. A logo
// always opens that team's page; pages that filter by team have their own menu.
PWHL.fillHeader = function (activeCode) {
  if (!META) return;
  const tb = META.teams_by_season || {};
  const latest = Object.keys(tb).sort((a, b) => Number(b) - Number(a))[0];
  let teams = (tb[latest] || []).filter(t => t.code !== 'TBD');
  teams = teams.slice().sort((a, b) => a.code.localeCompare(b.code));
  document.getElementById('logo-strip').innerHTML = teams.map(t => `
    <a href="${teamHref(t.code)}" title="${esc(t.name)}" aria-label="${esc(t.name)} team page" class="${t.code === activeCode ? 'active' : ''}" style="--tc:${teamColor(t.code)}">
      ${PWHL.image(t.logo, '', '')}
    </a>`).join('');
  PWHL.revealActive(document.getElementById('logo-strip'));
  const d = META.last_game_date;
  const through = d ? 'Games through ' + new Date(d + 'T12:00:00').toLocaleDateString('en-CA', { day: 'numeric', month: 'short', year: 'numeric' }) : '';
  const refreshed = `Data refreshed ${META.generated_at.slice(0, 10)}`;
  const top = document.getElementById('data-through');
  if (!top.textContent) top.textContent = through;
  top.title = refreshed;
  // The top bar hides the date on small screens, so the footer always has it.
  const footer = document.querySelector('body > footer');
  if (footer && !footer.querySelector('.footer-dates')) {
    const dates = document.createElement('span');
    dates.className = 'footer-dates';
    dates.textContent = [through, refreshed].filter(Boolean).join(' · ');
    footer.append(dates);
  }
};

// ----------------------------------------------------------------- theme
// Called by the site theme pill (window.setTheme) and the hidden toggle.
// Pages register a re-render with PWHL.onTheme(fn).
const _themeHooks = [];
PWHL.onTheme = fn => _themeHooks.push(fn);
function setTheme(mode) {
  document.documentElement.setAttribute('data-theme', mode);
  try { localStorage.setItem('ov-theme', mode); } catch (e) {}
  refreshChartColors();
  _themeHooks.forEach(fn => fn(mode));
}
window.setTheme = setTheme;

// ---------------------------------------------------------------- loader
const _DATA_VARS = {
  meta: v => META = v, standings: v => STANDINGS = v, leaders: v => LEADERS = v, games: v => GAMES = v,
  shot_map: v => SHOTMAP = v, events: v => EVENTS = v, bracket: v => BRACKET = v, transactions: v => TXN = v,
  awards: v => AWARDS = v, elo: v => ELO = v,
  goalies: v => GOALIES = v, rapsheet: v => RAPSHEET = v, rosters: v => ROSTERS = v, lines: v => LINES = v,
  players_index: v => PINDEX = v,
  movement: v => MOVEMENT = v,
  team_shots: v => TEAM_SHOTS = v,
  overview: v => OVERVIEW = v,
  team_awards: v => TEAM_AWARDS = v,
  team_players: v => TEAM_PLAYERS = v,
  game_teasers: v => TEASERS = v,
  quiz: v => QUIZ = v,
};
// Model outputs and other extras may be missing; the core files may not.
const _OPTIONAL = new Set(['elo', 'goalies', 'rapsheet', 'rosters', 'lines', 'players_index', 'team_shots', 'game_teasers']);
PWHL.load = function (names, versions = {}) {
  return Promise.all(names.map(n => fetch(DATA_BASE + 'pwhl_' + n + '.json'
    + (versions[n] ? '?v=' + encodeURIComponent(versions[n]) : ''))
    .then(r => { if (!r.ok) throw new Error(n + ': HTTP ' + r.status); return r.json(); })
    .then(v => _DATA_VARS[n](v))
    .catch(err => { if (_OPTIONAL.has(n)) { _DATA_VARS[n](null); } else { throw err; } }))).then(() => {
      const loading = document.getElementById('page-loading');
      if (loading) loading.hidden = true;
    });
};
PWHL.fail = function (err) {
  console.error(err);
  const e = document.getElementById('load-error');
  const loading = document.getElementById('page-loading');
  if (loading) loading.hidden = true;
  PWHL.showError(e, e && e.textContent.trim() || undefined);
};

// --------------------------------------------------------- season picker
// The chosen season follows you between pages (URL ?season=, then the last
// pick, then the current regular season).
PWHL.wantedSeasons = function () {
  const fromUrl = new URLSearchParams(location.search).get('season');
  let saved = null;
  try { saved = localStorage.getItem('pwhl-season'); } catch (e) {}
  return [fromUrl, saved, META.current_season_id].filter(Boolean);
};
// Splits "2026 Playoffs" and friends into a hockey year and a part of it, so
// playoffs sit with the season they ended: { year: '2025-26', part: 'playoffs' }.
PWHL.SEASON_PARTS = [['pre', 'Preseason'], ['regular', 'Regular'], ['playoffs', 'Playoffs']];
PWHL.seasonInfo = function (sid) {
  const name = seasonName(sid), label = name.split(' ')[0];
  if (/Pre-?season/i.test(name)) return { year: label, part: 'pre' };
  if (!/Playoffs/.test(name)) return { year: label, part: 'regular' };
  const regular = META.seasons.map(s => s.name).filter(n => /Regular/.test(n)).map(n => n.split(' ')[0]);
  return { year: regular.find(y => y.slice(-2) === label.slice(-2)) || label, part: 'playoffs' };
};
PWHL.initialSeason = function (valid) {
  for (const wanted of PWHL.wantedSeasons()) {
    if (valid.includes(wanted)) return wanted;
    // This page lacks that part of the season: stay in the same year.
    const { year } = PWHL.seasonInfo(wanted);
    const same = valid.filter(s => PWHL.seasonInfo(s).year === year);
    if (same.length) return same.find(s => PWHL.seasonInfo(s).part === 'regular') || same[0];
  }
  return valid[valid.length - 1];
};
// Draws the season control in the header: a menu of years, plus buttons for the
// parts of that year this page has. onChange(seasonId) re-renders the page.
PWHL.seasonSelect = function (seasonIds, onChange) {
  currentSeasonId = PWHL.initialSeason(seasonIds);
  // A page without the season you're on shows another one, but that stand-in
  // isn't your pick, so it must not follow you to the other pages.
  if (currentSeasonId && currentSeasonId === PWHL.wantedSeasons()[0]) PWHL.rememberSeason(currentSeasonId);
  PWHL.drawSeasonBar(seasonIds, onChange);
  return currentSeasonId;
};
PWHL.drawSeasonBar = function (seasonIds, onChange) {
  const bar = document.getElementById('season-bar');
  bar.hidden = !seasonIds.length;
  if (bar.hidden) return;
  const inYear = {};  // year -> { part: season id }
  seasonIds.slice().sort((a, b) => Number(b) - Number(a)).forEach(s => {
    const { year, part } = PWHL.seasonInfo(s);
    (inYear[year] = inYear[year] || {})[part] = s;
  });
  const now = PWHL.seasonInfo(currentSeasonId);
  const partsIn = year => PWHL.SEASON_PARTS.filter(([part]) => inYear[year][part]);
  const partName = PWHL.SEASON_PARTS.find(([part]) => part === now.part)[1];
  const parts = partsIn(now.year);
  // Years read newest first; "2024" sorts after "2024-25" that way too.
  bar.innerHTML = `<select id="season-select" class="ov-select" aria-label="${partName === 'Regular' ? 'Regular season' : partName}">${Object.keys(inYear).sort().reverse()
    .map(y => `<option value="${esc(y)}"${y === now.year ? ' selected' : ''}>${esc(y)}</option>`).join('')}</select>
    ${parts.length > 1 ? `<span class="season-parts">${parts.map(([part, label]) =>
      `<button type="button" data-part="${part}" aria-pressed="${part === now.part}">${label}</button>`).join('')}</span>` : ''}`;
  const pick = (year, part, focus) => {
    const available = inYear[year];
    PWHL.rememberSeason(available[part] || available.regular || available[partsIn(year)[0][0]]);
    PWHL.drawSeasonBar(seasonIds, onChange);
    bar.querySelector(focus)?.focus({ preventScroll: true });
    onChange(currentSeasonId);
  };
  bar.querySelector('select').addEventListener('change', e => pick(e.target.value, now.part, 'select'));
  bar.querySelectorAll('button').forEach(b => b.addEventListener('click', () =>
    pick(now.year, b.dataset.part, `[data-part="${b.dataset.part}"]`)));
};
// Seasons that have regular-season standings or skater lines.
PWHL.statSeasons = () => META.seasons.map(s => s.season_id)
  .filter(s => (STANDINGS && STANDINGS[s] && STANDINGS[s].length) || (AWARDS && AWARDS[s]));

// --------------------------------------------------------- player search
PWHL.playerSearch = function (form) {
  const input = form.querySelector('input');
  input.removeAttribute('list');
  form.querySelector('datalist')?.remove();
  const results = document.createElement('div'), status = document.createElement('p');
  results.className = 'player-search-results';
  status.className = 'player-search-status';
  status.id = `${input.id}-status`;
  status.setAttribute('role', 'status');
  input.setAttribute('aria-describedby', status.id);
  form.append(status, results);
  let rows = [], ready = false;
  const matches = () => {
    const q = PWHL.normaliseSearch(input.value);
    return q ? rows.filter(p => PWHL.normaliseSearch(p.name).includes(q)) : [];
  };
  const renderMatches = () => {
    if (!ready) return;
    const found = matches();
    status.textContent = !input.value.trim() ? '' : !found.length ? 'No matching players. Try another name.'
      : `${found.length} matching player${found.length === 1 ? '' : 's'}.${found.length > 10 ? ' Showing the first 10; narrow your search.' : ' Choose a player below.'}`;
    results.innerHTML = found.length ? `<ul>${found.slice(0, 10).map(p => `<li><a href="${esc(playerHref(p.id))}">${esc(p.name)} <small>${esc([p.team ? 'Latest roster: ' + p.team : '', p.pos].filter(Boolean).join(' · '))}</small></a></li>`).join('')}</ul>` : '';
  };
  status.textContent = 'Loading player search…';
  fetch(DATA_BASE + 'pwhl_players_index.json').then(r => { if (!r.ok) throw new Error('Player search unavailable'); return r.json(); }).then(data => {
    PINDEX = rows = data;
    ready = true;
    renderMatches();
  }).catch(() => { status.textContent = ''; PWHL.showError(results, 'Player search could not load. Try again.'); });
  input.addEventListener('input', renderMatches);
  form.addEventListener('submit', e => {
    e.preventDefault();
    if (!ready) return;
    const found = matches();
    if (found.length === 1) window.location.href = playerHref(found[0].id);
    else { renderMatches(); results.querySelector('a')?.focus(); }
  });
  // Season changes affect the result links even when the query stays the same.
  form.refreshMatches = renderMatches;
};

// --------------------------------------------------------- chart helpers
function baseOptions(overrides = {}) {
  const base = {
    responsive: true, maintainAspectRatio: false,
    plugins: {
      legend: { labels: { color: cssVar('--ink-2'), font: { family: 'Inter', size: 12 }, boxWidth: 12, usePointStyle: true } },
      tooltip: { backgroundColor: cssVar('--bg-3'), titleColor: cssVar('--ink'), bodyColor: cssVar('--ink-2'), borderColor: cssVar('--line'), borderWidth: 1 },
    },
    scales: {
      x: { ticks: { color: cssVar('--ink-3'), font: { size: 12 } }, grid: { color: cssVar('--line') } },
      y: { ticks: { color: cssVar('--ink-3'), font: { size: 12 } }, grid: { color: cssVar('--line') } },
    },
  };
  // Merge `plugins` one level deep so a chart that only hides its legend keeps
  // the themed tooltip.
  const { plugins, ...rest } = overrides;
  Object.assign(base, rest);
  if (plugins) Object.assign(base.plugins, plugins);
  return base;
}
function chartNumber(value) {
  if (value == null || value === '') return '—';
  if (typeof value === 'number' && Number.isFinite(value))
    return value.toLocaleString(undefined, { maximumFractionDigits: 2 });
  if (typeof value === 'object') {
    if (value.y != null) return `${chartNumber(value.x)}: ${chartNumber(value.y)}`;
    return Object.entries(value).map(([k, v]) => `${k}: ${chartNumber(v)}`).join(', ');
  }
  return String(value);
}
function chartDataTable(chart, links = []) {
  const canvas = chart.canvas;
  const id = `${canvas.id}-data`;
  document.getElementById(id)?.remove();
  const card = canvas.closest('.card');
  const titleNode = card && Array.from(card.querySelectorAll('.card-title'))
    .filter(node => node.compareDocumentPosition(canvas) & Node.DOCUMENT_POSITION_FOLLOWING).pop();
  const title = titleNode?.innerText.trim()
    || canvas.getAttribute('aria-label') || 'Chart';
  const labels = chart.data.labels || [];
  const sets = chart.data.datasets || [];
  const extra = chart.a11yDetails || [];
  const hasExtra = extra.some(Boolean);
  const count = Math.max(labels.length, ...sets.map(ds => (ds.data || []).length), 0);
  const heads = sets.map((ds, i) => ds.label || `Series ${i + 1}`);
  const rows = Array.from({ length: count }, (_, i) => {
    const label = labels[i] == null ? `Item ${i + 1}` : String(labels[i]);
    const item = links[i] ? `<a href="${esc(links[i].href)}">${esc(label)}</a>` : esc(label);
    return `<tr><th scope="row">${item}</th>${sets.map(ds => `<td>${esc(chartNumber((ds.data || [])[i]))}</td>`).join('')}${hasExtra ? `<td>${esc(extra[i] || '')}</td>` : ''}</tr>`;
  }).join('');
  const details = document.createElement('details');
  details.className = 'chart-data';
  details.id = id;
  details.innerHTML = `<summary>View chart data</summary><div class="chart-data-scroll"><table class="tbl"><caption>${esc(title)}</caption><thead><tr><th scope="col">Category</th>${heads.map(h => `<th scope="col">${esc(h)}</th>`).join('')}${hasExtra ? '<th scope="col">Details</th>' : ''}</tr></thead><tbody>${rows || `<tr><td colspan="${heads.length + 1 + Number(hasExtra)}">No chart data.</td></tr>`}</tbody></table></div>`;
  const frame = canvas.closest('.cw, .cw-lg, .cw-sm') || canvas;
  frame.insertAdjacentElement('afterend', details);
  canvas.setAttribute('role', 'img');
  canvas.setAttribute('aria-label', `${title} chart. A data table follows.`);
}
function trackChart(chart, links = []) {
  CHARTS.push(chart);
  chartDataTable(chart, links);
  return chart;
}
function refreshChartColors() {
  CHARTS.forEach(chart => {
    if (!chart.options.plugins) return;
    chart.options.plugins.legend.labels.color = cssVar('--ink-2');
    chart.options.plugins.tooltip.backgroundColor = cssVar('--bg-3');
    chart.options.plugins.tooltip.titleColor = cssVar('--ink');
    chart.options.plugins.tooltip.bodyColor = cssVar('--ink-2');
    chart.options.plugins.tooltip.borderColor = cssVar('--line');
    Object.values(chart.options.scales || {}).forEach(s => { if (s.ticks) s.ticks.color = cssVar('--ink-3'); if (s.grid && s.grid.display !== false) s.grid.color = cssVar('--line'); });
    chart.update('none');
  });
}
function destroyChart(id) {
  const idx = CHARTS.findIndex(c => c.canvas && c.canvas.id === id);
  if (idx >= 0) {
    CHARTS[idx].destroy();
    document.getElementById(`${id}-data`)?.remove();
    CHARTS.splice(idx, 1);
  }
}
// Legend for "team colour, solid vs. faded" bar pairs: neutral swatches,
// since each bar's actual colour is its team's.
function pairedLegend() {
  return { labels: { color: cssVar('--ink-2'), font: { family: 'Inter', size: 12 }, boxWidth: 12,
    generateLabels: chart => chart.data.datasets.map((ds, i) => ({
      text: ds.label, datasetIndex: i, hidden: !chart.isDatasetVisible(i), fontColor: cssVar('--ink-2'),
      fillStyle: i === 0 ? cssVar('--ink-2') : 'transparent', strokeStyle: cssVar('--ink-2'), lineWidth: 1,
    })) } };
}
// Tab buttons: wires a .tabs container so clicking sets .active and calls fn(value).
PWHL.tabs = function (wrap, attr, fn) {
  wrap.querySelectorAll('.tab-btn').forEach(btn => btn.addEventListener('click', () => {
    wrap.querySelectorAll('.tab-btn').forEach(b => b.classList.toggle('active', b === btn));
    fn(btn.dataset[attr]);
  }));
};

// Small formatters shared by several pages.
const signed2 = v => v == null ? '—' : (v > 0 ? '+' : '') + v.toFixed(2);
const signedCell = v => `<span style="color:${v > 0 ? 'var(--green)' : v < 0 ? 'var(--red)' : 'inherit'}">${signed2(v)}</span>`;
const mmss = secs => Math.floor(secs / 60) + ':' + String(Math.round(secs % 60)).padStart(2, '0');
const pctFmt = v => v == null ? '—' : v >= 0.995 ? '>99%' : v > 0 && v < 0.005 ? '<1%' : Math.round(v * 100) + '%';
// "2026-12-05" -> "Dec 5" (parsed as a local date, not UTC midnight).
const shortDate = iso => { if (!iso) return ''; const [y, m, d] = iso.split('-').map(Number); return new Date(y, m - 1, d).toLocaleDateString('en-CA', { month: 'short', day: 'numeric' }); };
function emptyTable(id, msg) {
  const table = typeof id === 'string' ? document.getElementById(id) : id;
  table.innerHTML = `<tbody><tr><td style="text-align:left;color:var(--ink-3)">${esc(msg)}</td></tr></tbody>`;
  collapseRows(table, 1);  // drops a stale "show all" button from the previous season
}
function teamLogo(seasonId, code) {
  const t = ((META.teams_by_season || {})[seasonId] || []).find(t => t.code === code);
  return PWHL.image(t && t.logo);
}
// Click-to-sort for a table built from `rows`: columns = [{key, label, get, fmt, num}].
PWHL.sortableTable = function (table, columns, rows, opts = {}) {
  let sortKey = opts.sortKey || columns.find(c => c.num).key, dir = -1;
  const draw = () => {
    const col = columns.find(c => c.key === sortKey);
    const sorted = rows.slice().sort((a, b) => {
      const va = col.get(a), vb = col.get(b);
      if (va == null && vb == null) return 0;
      if (va == null) return 1;
      if (vb == null) return -1;
      return (typeof va === 'string' ? va.localeCompare(vb) : va - vb) * dir;
    });
    table.innerHTML = `<thead><tr><th scope="col">#</th>${columns.map(c => `<th scope="col" data-k="${c.key}" class="sortable${c.key === sortKey ? ' sorted' : ''}"${c.key === sortKey ? ` aria-sort="${dir < 0 ? 'descending' : 'ascending'}"` : ''}><button type="button" class="table-sort" title="${esc(c.title || '')}" aria-label="Sort by ${esc(c.label)}${c.title ? ': ' + esc(c.title) : ''}">${esc(c.label)}<span aria-hidden="true">${c.key === sortKey ? (dir < 0 ? ' ▾' : ' ▴') : ''}</span></button></th>`).join('')}</tr></thead>
      <tbody>${sorted.map((r, i) => `<tr><td class="rank-badge">${i + 1}</td>${columns.map(c => `<td${c.key === sortKey ? ' class="pts-cell"' : ''}>${c.fmt ? c.fmt(c.get(r), r) : esc(c.get(r))}</td>`).join('')}</tr>`).join('') || `<tr><td colspan="${columns.length + 1}">No results for these filters.</td></tr>`}</tbody>`;
    table.querySelectorAll('th[data-k]').forEach(th => th.addEventListener('click', () => {
      const k = th.dataset.k;
      const c = columns.find(c => c.key === k);
      const restoreFocus = th.contains(document.activeElement);
      dir = k === sortKey ? -dir : (c.num ? -1 : 1);
      sortKey = k; draw();
      if (restoreFocus) [...table.querySelectorAll('th[data-k]')].find(el => el.dataset.k === k)?.querySelector('button').focus({preventScroll:true});
      let status = table.parentElement.querySelector('.table-sort-status');
      if (!status) { status = document.createElement('p'); status.className = 'table-sort-status visually-hidden'; status.setAttribute('role', 'status'); table.before(status); }
      status.textContent = `Sorted by ${c.label}, ${dir < 0 ? 'descending' : 'ascending'}.`;
    }));
    collapseRows(table, opts.show || 25, opts.noun || 'rows');
  };
  draw();
};
