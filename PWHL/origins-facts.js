// Story cards for origins.html, drawn from data/json/pwhl_origins_facts.json.
// Built with DOM calls and textContent only; no HTML strings from data.
(function () {
  const MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  const nf = new Intl.NumberFormat('en-CA');

  function el(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text != null) node.textContent = text;
    return node;
  }

  function playerLink(p) {
    const a = el('a', 'fact-player', p.name);
    a.href = `player.html?id=${encodeURIComponent(p.id)}`;
    return a;
  }

  function playerList(players) {
    const span = el('span', 'fact-players');
    players.forEach((p, i) => {
      if (i) span.append(', ');
      span.append(playerLink(p));
      if (p.team) span.append(` (${p.team})`);
    });
    return span;
  }

  function card(title, lead, wide) {
    const c = el('article', 'card fact-card' + (wide ? ' fact-wide' : ''));
    c.append(el('h2', null, title));
    if (lead) c.append(el('p', 'fact-lead', lead));
    return c;
  }

  function bars(rows, valueKey, fmt) {
    const max = Math.max(...rows.map(r => r[valueKey]), 1);
    const list = el('ol', 'fact-bars');
    rows.forEach(r => {
      const li = el('li');
      li.append(el('span', 'fact-bar-label', r.label));
      const track = el('span', 'fact-bar-track');
      const fill = el('span', 'fact-bar-fill');
      fill.style.width = `${Math.max(2, (r[valueKey] / max) * 100)}%`;
      track.append(fill);
      li.append(track, el('span', 'fact-bar-value', fmt(r)));
      list.append(li);
    });
    return list;
  }

  function whereCard(d) {
    const c = card('Who produces the most players?', null, true);
    const tabs = el('div', 'fact-tabs');
    const body = el('div', 'fact-split');
    const modes = {
      total: {
        label: 'Total players',
        countries: d.countries.slice(0, 8).map(r => ({label: r.country, v: r.players, n: r.players, pm: r.per_million})),
        regions: d.regions.slice(0, 8).map(r => ({label: `${r.region}${r.country === 'Canada' ? '' : ' (US)'}`, v: r.players, n: r.players, pm: r.per_million})),
        fmt: r => String(r.n),
      },
      capita: {
        label: 'Per million residents',
        countries: d.countries.filter(r => r.per_million && r.players >= d.per_capita_min_players)
          .sort((a, b) => b.per_million - a.per_million).slice(0, 8)
          .map(r => ({label: r.country, v: r.per_million, n: r.players, pm: r.per_million})),
        regions: d.regions.filter(r => r.per_million && r.players >= d.per_capita_min_players)
          .sort((a, b) => b.per_million - a.per_million).slice(0, 8)
          .map(r => ({label: `${r.region}${r.country === 'Canada' ? '' : ' (US)'}`, v: r.per_million, n: r.players, pm: r.per_million})),
        fmt: r => `${r.pm.toFixed(1)} · ${r.n} ${r.n === 1 ? 'player' : 'players'}`,
      },
    };
    function show(mode) {
      const m = modes[mode];
      body.replaceChildren();
      const left = el('div'), right = el('div');
      left.append(el('h3', null, 'Countries'), bars(m.countries, 'v', m.fmt));
      right.append(el('h3', null, 'Canadian provinces and US states'), bars(m.regions, 'v', m.fmt));
      body.append(left, right);
      [...tabs.children].forEach(b => b.setAttribute('aria-pressed', String(b.dataset.mode === mode)));
    }
    Object.keys(modes).forEach(mode => {
      const b = el('button', 'fact-tab', modes[mode].label);
      b.type = 'button';
      b.dataset.mode = mode;
      b.addEventListener('click', () => show(mode));
      tabs.append(b);
    });
    c.append(tabs, body);
    c.append(el('p', 'fact-note', `Per-capita lists need at least ${d.per_capita_min_players} players so one-player places don't top the chart. Region populations: 2021 Canadian and 2020 US censuses.`));
    show('total');
    return c;
  }

  function smallestCard(d) {
    const c = card('Smallest hometowns', 'Pro hockey players from places with fewer residents than a decent high school.');
    const list = el('ol', 'fact-list');
    d.smallest_hometowns.slice(0, 8).forEach(s => {
      const li = el('li');
      li.append(el('strong', null, s.place), el('span', 'fact-meta', ` · pop. ${nf.format(s.population)} · `), playerList(s.players));
      list.append(li);
    });
    c.append(list);
    c.append(el('p', 'fact-note', `Only towns GeoNames lists (${d.hometowns_sized} of ${d.hometowns_sized + d.hometowns_unsized} places); hamlets under 500 people are not sized, so the true smallest may be missing.`));
    return c;
  }

  function sameTownCard(d) {
    const c = card('Same town, different jerseys', 'Towns that sent several players to the league.');
    const list = el('ol', 'fact-list');
    d.same_town.slice(0, 8).forEach(g => {
      const li = el('li');
      li.append(el('strong', null, `${g.place} · ${g.count}`));
      li.append(el('br'), playerList(g.players));
      list.append(li);
    });
    c.append(list);
    return c;
  }

  function birthdayCard(d) {
    const b = d.birthdays;
    const c = card('Birthday coincidences', null);
    const list = el('ul', 'fact-list');
    function item(label, ...nodes) {
      const li = el('li');
      li.append(el('strong', null, label));
      nodes.forEach(n => li.append(typeof n === 'string' ? document.createTextNode(n) : n));
      list.append(li);
    }
    const top = b.most_shared_days[0];
    if (top) item(`${MONTHS[top.month - 1]} ${top.day}: ${top.count} players. `, playerList(top.players));
    b.exact_twins.slice(0, 3).forEach(t => item(`Same birth date, ${t.date}: `, playerList(t.players)));
    if (b.exact_twins.length > 3) item(`${b.exact_twins.length - 3} more pairs born on the exact same date.`);
    if (b.leap_day.length) item('Leap-day babies: ', playerList(b.leap_day));
    const o = b.oldest[0], y = b.youngest[0];
    if (o) item(`Oldest: ${o.dob}. `, playerList([o]));
    if (y) item(`Youngest: ${y.dob}. `, playerList([y]));
    c.append(list);
    return c;
  }

  function distanceCard(d) {
    const c = card('Home ice, or not', 'Straight-line distance from hometown to the home arena of the player’s latest club.', true);
    const split = el('div', 'fact-split');
    [['Closest to home', d.distance.closest], ['Farthest from home', d.distance.farthest]].forEach(([title, rows]) => {
      const col = el('div');
      col.append(el('h3', null, title));
      const list = el('ol', 'fact-list');
      rows.forEach(r => {
        const li = el('li');
        li.append(el('strong', null, `${nf.format(r.km)} km`), ' · ', playerLink(r), ` (${r.team}): ${r.place} → ${r.arena}`);
        list.append(li);
      });
      col.append(list);
      split.append(col);
    });
    c.append(split);
    c.append(el('p', 'fact-note', `Measured for ${d.distance.players_measured} players whose hometown could be placed. Straight-line, not driving.`));
    return c;
  }

  window.originsFacts = function (data, mount) {
    mount.replaceChildren(
      whereCard(data), smallestCard(data), sameTownCard(data), birthdayCard(data), distanceCard(data));
    const src = document.getElementById('origins-facts-source');
    if (src) src.textContent = `${data.scope} ${data.attribution}`;
  };
})();
