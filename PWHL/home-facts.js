// "Did you know?" strip for pwhl.html. Builds one-line oddities from the origins,
// team-oddities and career-quirks JSON, then shows four at a time (shuffle button).
// DOM calls and textContent only; the data never goes through innerHTML.
(function () {
  const nf = new Intl.NumberFormat('en-CA');
  const SHOWN = 4;
  const MONTHS = ['January','February','March','April','May','June','July','August','September','October','November','December'];

  function el(tag, cls, text) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  const getJson = name => fetch(`data/json/${name}.json?v=home-facts-1`)
    .then(r => { if (!r.ok) throw Error(`${name} HTTP ${r.status}`); return r.json(); });

  function originsFacts(o) {
    const out = [];
    const cap = o.regions.filter(r => r.per_million && r.players >= o.per_capita_min_players)
      .sort((a, b) => b.per_million - a.per_million)[0];
    if (cap) out.push({tag: 'Origins', href: 'origins.html', text: `${cap.region} has produced ${cap.players} PWHL players, ${cap.per_million.toFixed(1)} per million residents, the most per capita of any province or state.`});
    const small = o.smallest_hometowns[0];
    if (small) out.push({tag: 'Origins', href: 'origins.html', text: `${small.place} has about ${nf.format(small.population)} residents and has sent ${small.players.length === 1 ? small.players[0].name : small.players.length + ' players'} to the league.`});
    const town = o.same_town[0];
    if (town) out.push({tag: 'Origins', href: 'origins.html', text: `${town.count} PWHL players come from ${town.place}.`});
    const day = o.birthdays.most_shared_days[0];
    if (day) out.push({tag: 'Origins', href: 'origins.html', text: `${day.count} players share a ${MONTHS[day.month - 1]} ${day.day} birthday.`});
    const far = o.distance.farthest[0];
    if (far) out.push({tag: 'Origins', href: 'origins.html', text: `${far.name} plays ${nf.format(far.km)} km from home: ${far.place} to ${far.arena}.`});
    return out;
  }

  function teamFacts(t) {
    const out = [];
    const sid = t.seasons['8'] ? '8' : Object.keys(t.seasons).pop();
    const season = t.seasons[sid];
    const label = season.label.replace(' Regular Season', '');
    const list = Object.values(season.teams);
    const top = (key, dir) => list.filter(x => x[key] != null).sort((a, b) => dir * (b[key] - a[key]))[0];
    let x = top('avg_age', 1);
    if (x) out.push({tag: 'Teams', href: 'teams.html', text: `${x.team} had the oldest roster in ${label}: ${x.avg_age} years on average.`});
    x = top('local_players', 1);
    if (x) out.push({tag: 'Teams', href: 'teams.html', text: `${x.team} dressed ${x.local_players} players who grew up within 100 km of their home arena in ${label}, the most in the league.`});
    x = top('travel_km', 1);
    if (x) out.push({tag: 'Teams', href: 'travel.html', text: `${x.team} travelled an estimated ${nf.format(x.travel_km)} km in ${label}, the most of any club.`});
    x = list.filter(r => r.top_first_name).sort((a, b) => b.top_first_name.count - a.top_first_name.count)[0];
    if (x) out.push({tag: 'Teams', href: 'teams.html', text: `${x.team} had ${x.top_first_name.count} players named ${x.top_first_name.name} in ${label}.`});
    return out;
  }

  function playerFacts(c) {
    const out = [];
    const hop = c.club_hoppers[0];
    if (hop) out.push({tag: 'Players', href: 'players.html', text: `${hop.name} has played for ${hop.clubs} clubs: ${hop.path}.`});
    const gap = c.layoffs[0];
    if (gap) out.push({tag: 'Players', href: 'players.html', text: `${gap.name} came back after ${nf.format(gap.days)} days between games.`});
    const old = c.oldest[0];
    if (old) out.push({tag: 'Players', href: 'players.html', text: `${old.name} was ${old.age} at their most recent game, the oldest age of any player to dress in the league.`});
    const iron = c.one_club_ironwomen[0];
    if (iron) out.push({tag: 'Players', href: 'players.html', text: `${iron.name} has ${iron.games} career games, all for ${iron.club}.`});
    if (c.ever_present) out.push({tag: 'Players', href: 'players.html', text: `${c.ever_present.count} players have appeared in every one of the three full regular seasons.`});
    return out;
  }

  // Small seeded shuffle so everyone sees the same opening set each day.
  function shuffled(items, seed) {
    const a = items.slice();
    let s = seed || 1;
    const rand = () => { s = (s * 1664525 + 1013904223) % 4294967296; return s / 4294967296; };
    for (let i = a.length - 1; i > 0; i--) {
      const j = Math.floor(rand() * (i + 1));
      [a[i], a[j]] = [a[j], a[i]];
    }
    return a;
  }

  window.homeFacts = function (mount) {
    Promise.all([getJson('pwhl_origins_facts'), getJson('pwhl_team_oddities'), getJson('pwhl_career_quirks')])
      .then(([o, t, c]) => {
        const facts = [...originsFacts(o), ...teamFacts(t), ...playerFacts(c)];
        if (!facts.length) throw Error('no facts');
        const today = new Date();
        let order = shuffled(facts, today.getFullYear() * 400 + today.getMonth() * 32 + today.getDate());
        let start = 0;
        const grid = el('div', 'fact-tiles dyk-grid');
        const btn = el('button', 'fact-tab', 'Show different facts');
        btn.type = 'button';
        function draw() {
          grid.replaceChildren();
          for (let i = 0; i < Math.min(SHOWN, order.length); i++) {
            const f = order[(start + i) % order.length];
            const a = el('a', 'fact-tile dyk-tile');
            a.href = f.href;
            a.append(el('div', 'kicker', f.tag), el('div', 'sub dyk-text', f.text));
            grid.append(a);
          }
        }
        btn.addEventListener('click', () => {
          start += SHOWN;
          if (start >= order.length) { order = shuffled(order, Date.now() % 100000); start = 0; }
          draw();
        });
        draw();
        mount.replaceChildren(grid, btn);
      })
      .catch(err => {
        console.error(err);
        mount.replaceChildren(el('p', 'fact-note', 'Could not load the facts. The rest of the page still works.'));
      });
  };
})();
