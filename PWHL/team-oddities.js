// "Team oddities" section for teams.html, from data/json/pwhl_team_oddities.json.
// DOM calls and textContent only; the data never goes through innerHTML.
(function () {
  let cache = null;
  const nf = new Intl.NumberFormat('en-CA');
  const MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];

  function el(tag, cls, text) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  const inchesToText = i => `${Math.floor(i / 12)}′${(i % 12).toFixed(1).replace(/\.0$/, '')}″`;

  // [kicker, team-pick function, value text, detail text]
  function tiles(teams) {
    const list = Object.entries(teams).map(([code, t]) => ({code, ...t}));
    const by = (key, dir) => list.filter(t => t[key] != null)
      .sort((a, b) => dir * (b[key] - a[key]))[0];
    const out = [];
    const add = (kicker, t, big, sub) => { if (t) out.push({kicker, code: t.code, team: t.team, big, sub}); };
    let t = by('avg_age', 1);       add('Oldest roster', t, `${t && t.avg_age} yrs avg`, t && t.oldest && `Eldest: ${t.oldest.name} (${t.oldest.age})`);
    t = by('avg_age', -1);          add('Youngest roster', t, `${t && t.avg_age} yrs avg`, t && t.youngest && `Youngest: ${t.youngest.name} (${t.youngest.age})`);
    t = by('avg_height_in', 1);     add('Tallest roster', t, t && inchesToText(t.avg_height_in) + ' avg', t && t.tallest && `Tallest: ${t.tallest.name} (${t.tallest.height})`);
    t = by('avg_height_in', -1);    add('Shortest roster', t, t && inchesToText(t.avg_height_in) + ' avg', t && t.shortest && `Shortest: ${t.shortest.name} (${t.shortest.height})`);
    t = by('lefty_pct', 1);         add('Most left-handed skaters', t, t && `${t.lefty_pct}% shoot left`, null);
    t = by('lefty_pct', -1);        add('Most right-handed skaters', t, t && `${100 - t.lefty_pct}% shoot right`, null);
    t = by('local_players', 1);     add('Most homegrown', t, t && `${t.local_players} players`, 'grew up within 100 km of the home arena');
    t = by('avg_home_km', 1);       add('Farthest from home', t, t && `${nf.format(t.avg_home_km)} km avg`, t && t.farthest_home && `Longest: ${t.farthest_home.name}, from ${t.farthest_home.place} (${nf.format(t.farthest_home.km)} km)`);
    t = by('avg_home_km', -1);      add('Closest to home', t, t && `${nf.format(t.avg_home_km)} km avg`, 'average hometown-to-arena distance');
    t = by('outside_na_pct', 1);    add('Most international', t, t && `${t.outside_na_pct}% outside N. America`, t && `${t.countries} countries on the roster`);
    t = by('travel_km', 1);         add('Most kilometres travelled', t, t && `${nf.format(t.travel_km)} km`, t && `about ${t.travel_hours} hours in transit (estimated)`);
    t = by('travel_km', -1);        add('Fewest kilometres travelled', t, t && `${nf.format(t.travel_km)} km`, t && `about ${t.travel_hours} hours in transit (estimated)`);
    const twins = list.filter(x => x.top_first_name).sort((a, b) => b.top_first_name.count - a.top_first_name.count)[0];
    add('Name twins', twins, twins && `${twins.top_first_name.count} players named ${twins.top_first_name.name}`, 'on the same roster');
    const bday = list.filter(x => x.shared_birthdays.length).sort((a, b) => b.shared_birthdays.length - a.shared_birthdays.length)[0];
    if (bday) {
      const b = bday.shared_birthdays[0];
      add('Shared birthdays', bday, `${bday.shared_birthdays.length} ${bday.shared_birthdays.length === 1 ? 'date' : 'dates'}`, `${MONTHS[b.month - 1]} ${b.day}: ${b.players.join(' & ')}`);
    }
    return out;
  }

  const COLS = [
    ['Players', t => t.players], ['Avg age', t => t.avg_age], ['Avg height', t => t.avg_height_in && inchesToText(t.avg_height_in)],
    ['Lefty %', t => t.lefty_pct], ['Avg km from home', t => t.avg_home_km && nf.format(t.avg_home_km)],
    ['Within 100 km', t => t.local_players], ['Outside N. America %', t => t.outside_na_pct], ['Countries', t => t.countries],
    ['Km travelled', t => t.travel_km && nf.format(t.travel_km)],
  ];

  function render(sid, mount) {
    mount.replaceChildren();
    const season = cache.seasons[sid];
    if (!season) {
      mount.append(el('p', 'fact-note', 'Team oddities cover regular seasons only. Pick a regular season to see them.'));
      return;
    }
    const grid = el('div', 'fact-tiles');
    tiles(season.teams).forEach(x => {
      const tile = el('div', 'fact-tile');
      tile.style.setProperty('--tc', typeof teamColor === 'function' ? teamColor(x.code) : '');
      tile.append(el('div', 'kicker', x.kicker), el('div', 'big', `${x.team}`), el('div', 'sub', x.big));
      if (x.sub) tile.append(el('div', 'sub', x.sub));
      grid.append(tile);
    });
    mount.append(grid);

    const wrap = el('div', 'fact-table-wrap');
    // Focusable, so the keyboard can scroll it sideways on narrow screens.
    wrap.tabIndex = 0;
    wrap.setAttribute('role', 'region');
    wrap.setAttribute('aria-label', 'Team oddities table');
    const table = el('table', 'fact-table');
    const head = el('tr');
    head.append(el('th', null, 'Team'));
    const showCols = COLS.filter(([, f]) => Object.values(season.teams).some(t => f(t) != null && f(t) !== ''));
    showCols.forEach(([label]) => head.append(el('th', null, label)));
    const thead = el('thead');
    thead.append(head);
    table.append(thead);
    const body = el('tbody');
    Object.values(season.teams).sort((a, b) => a.team.localeCompare(b.team)).forEach(t => {
      const tr = el('tr');
      tr.append(el('td', null, t.team));
      showCols.forEach(([, f]) => tr.append(el('td', null, f(t) == null ? '–' : String(f(t)))));
      body.append(tr);
    });
    table.append(body);
    wrap.append(table);
    mount.append(wrap);
    mount.append(el('p', 'fact-note',
      `Players who appeared in a game for the club in ${season.label}. Ages as of season start. Hometown distances are straight-line from city reference points (GeoNames, CC-BY) to the club's most-used home arena; players whose hometown could not be sized are left out of those columns. Travel is the estimate from the Travel page and exists for 2025–26 only.`));
  }

  window.renderTeamOddities = function (sid) {
    const mount = document.getElementById('team-oddities-body');
    if (!mount) return;
    const go = () => render(String(sid), mount);
    if (cache) return go();
    fetch('data/json/pwhl_team_oddities.json?v=oddities-1')
      .then(r => { if (!r.ok) throw Error(`Team oddities HTTP ${r.status}`); return r.json(); })
      .then(d => { cache = d; go(); })
      .catch(err => {
        console.error(err);
        mount.replaceChildren(el('p', 'fact-note', 'Could not load the team oddities. Check your connection and try again.'));
      });
  };
})();
