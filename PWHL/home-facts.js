// Fact of the day banner and "Did you know?" strip for pwhl.html. Builds one-line
// oddities from the origins, team-oddities and career-quirks JSON. The banner shows
// one fact a day (same for everyone); the strip shows four others, with a shuffle.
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
  const loaded = {};
  const getJson = name => loaded[name] || (loaded[name] = fetch(`data/json/${name}.json?v=home-facts-1`)
    .then(r => { if (!r.ok) throw Error(`${name} HTTP ${r.status}`); return r.json(); }));

  // Each fact: id (used in ?fact= share links, so keep it stable), icon, a short
  // label, the number to blow up, and a sentence that makes sense on its own.
  function originsFacts(o) {
    const out = [];
    const add = (id, icon, label, big, text) => out.push({id, icon, label, big, text, href: 'origins.html', more: 'See player origins'});
    const cap = o.regions.filter(r => r.per_million && r.players >= o.per_capita_min_players)
      .sort((a, b) => b.per_million - a.per_million)[0];
    if (cap) add('per-capita', 'origins', 'Hockey factory', `${cap.per_million.toFixed(1)} per million`, `${cap.region} has produced ${cap.players} PWHL players, ${cap.per_million.toFixed(1)} per million residents, the most per capita of any province or state.`);
    const small = o.smallest_hometowns[0];
    if (small) add('small-town', 'origins', 'Smallest hometown', `${nf.format(small.population)} people`, `${small.place} has about ${nf.format(small.population)} residents and has sent ${small.players.length === 1 ? small.players[0].name : small.players.length + ' players'} to the league.`);
    const town = o.same_town[0];
    if (town) add('same-town', 'origins', 'Something in the water', `${town.count} players`, `${town.count} PWHL players come from ${town.place}.`);
    const day = o.birthdays.most_shared_days[0];
    if (day) add('birthday', 'cake', 'Busiest birthday', `${MONTHS[day.month - 1]} ${day.day}`, `${day.count} players share a ${MONTHS[day.month - 1]} ${day.day} birthday.`);
    const twins = o.birthdays.exact_twins[0];
    if (twins) {
      const [y, m, d] = twins.date.split('-').map(Number);
      const names = twins.players.map(p => p.name);
      add('birthday-twins', 'cake', 'Birthday twins', `${MONTHS[m - 1]} ${d}, ${y}`, `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]} were born on exactly the same day: ${MONTHS[m - 1]} ${d}, ${y}.`);
    }
    const near = o.distance.closest[0];
    if (near) add('close-to-home', 'origins', 'Shortest trip home', `${nf.format(near.km)} km`, `${near.name} plays about ${nf.format(near.km)} km from home: ${near.place} to ${near.arena}.`);
    return out;
  }

  function teamFacts(t) {
    const out = [];
    const add = (id, icon, label, big, text, href = 'teams.html', more = 'See team oddities') => out.push({id, icon, label, big, text, href, more});
    const sid = t.seasons['8'] ? '8' : Object.keys(t.seasons).pop();
    const season = t.seasons[sid];
    const label = season.label.replace(' Regular Season', '');
    const list = Object.values(season.teams);
    const top = (key, dir) => list.filter(x => x[key] != null).sort((a, b) => dir * (b[key] - a[key]))[0];
    let x = top('avg_age', 1);
    if (x) add('oldest-roster', 'cake', 'Oldest roster', `${x.avg_age} years`, `${x.team} had the oldest roster in ${label}: ${x.avg_age} years on average.`);
    x = top('avg_age', -1);
    if (x) add('youngest-roster', 'cake', 'Youngest roster', `${x.avg_age} years`, `${x.team} had the youngest roster in ${label}: ${x.avg_age} years on average.`);
    x = top('local_players', 1);
    if (x) add('homegrown', 'teams', 'Most homegrown', `${x.local_players} locals`, `${x.team} dressed ${x.local_players} players who grew up within 100 km of their home arena in ${label}, the most in the league.`);
    // Current rosters come from game logs, so this follows players who changed clubs.
    const now = Object.values(t.seasons[Object.keys(t.seasons).pop()].teams);
    x = now.filter(r => r.farthest_home).sort((a, b) => b.farthest_home.km - a.farthest_home.km)[0];
    if (x) add('far-from-home', 'origins', 'Farthest from home', `${nf.format(x.farthest_home.km)} km`, `${x.farthest_home.name} plays for ${x.team}, ${nf.format(x.farthest_home.km)} km from home in ${x.farthest_home.place}.`);
    x = top('travel_km', 1);
    if (x) add('road-warriors', 'travel', 'Road warriors', `${nf.format(x.travel_km)} km`, `${x.team} travelled an estimated ${nf.format(x.travel_km)} km in ${label}, the most of any club.`, 'travel.html', 'Follow the trips');
    x = list.filter(r => r.top_first_name).sort((a, b) => b.top_first_name.count - a.top_first_name.count)[0];
    if (x) add('same-name', 'teams', 'Confusing dressing room', `${x.top_first_name.count} × ${x.top_first_name.name}`, `${x.team} had ${x.top_first_name.count} players named ${x.top_first_name.name} in ${label}.`);
    return out;
  }

  function playerFacts(c) {
    const out = [];
    const add = (id, icon, label, big, text) => out.push({id, icon, label, big, text, href: 'players.html', more: 'See player quirks'});
    const hop = c.club_hoppers[0];
    if (hop) add('club-hopper', 'movement', 'Never unpacks', `${hop.clubs} clubs`, `${hop.name} has played for ${hop.clubs} clubs: ${hop.path}.`);
    const gap = c.layoffs[0];
    if (gap) add('long-layoff', 'replay', 'Longest comeback', `${nf.format(gap.days)} days`, `${gap.name} came back after ${nf.format(gap.days)} days between games.`);
    const old = c.oldest[0];
    if (old) add('oldest-player', 'players', 'Still got it', `${old.age} years`, `${old.name} was ${old.age} at their most recent game, the oldest age of any player to dress in the league.`);
    const iron = c.one_club_ironwomen[0];
    if (iron) add('one-club', 'teams', 'One jersey only', `${iron.games} games`, `${iron.name} has ${iron.games} career games, all for ${iron.club}.`);
    const most = c.most_games[0];
    if (most) add('most-games', 'players', 'Always dressed', `${most.games} games`, `${most.name} has played ${most.games} PWHL games, the most of anyone.`);
    if (c.ever_present) add('ever-present', 'players', 'Here since day one', `${c.ever_present.count} players`, `${c.ever_present.count} players have appeared in every one of the three full regular seasons.`);
    if (c.one_game && c.one_game.count) add('one-game', 'players', 'One and done', `${c.one_game.count} players`, `${c.one_game.count} players dressed for exactly one game and haven't played since.`);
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

  function icon(id, cls) {
    const NS = 'http://www.w3.org/2000/svg';
    const wrap = el('span', cls);
    wrap.setAttribute('aria-hidden', 'true');
    const svg = document.createElementNS(NS, 'svg');
    svg.setAttribute('viewBox', '0 0 96 64');
    svg.setAttribute('focusable', 'false');
    const use = document.createElementNS(NS, 'use');
    // "awards:goon" borrows a drawing from the awards set.
    use.setAttribute('href', id.startsWith('awards:') ? `icon-concepts/awards.svg?v=awards-redraw-1#${id.slice(7)}` : `icon-concepts/explore.svg?v=explore-3#${id}`);
    svg.append(use);
    wrap.append(svg);
    return wrap;
  }

  // Share links open the same fact later, and always point at the public site.
  function shareUrl(id) {
    const local = ['localhost', '127.0.0.1'].includes(location.hostname);
    const url = new URL(local ? 'https://ottawavisuals.github.io/Ottawa-Visuals/PWHL/pwhl.html' : location.origin + location.pathname);
    url.searchParams.set('fact', id);
    return url.href;
  }

  async function share(fact, status) {
    const url = shareUrl(fact.id);
    // Phones get the native share sheet; elsewhere copying is quicker.
    if (navigator.share && matchMedia('(pointer: coarse)').matches) {
      try { await navigator.share({ title: 'PWHL fact of the day', text: fact.text, url }); return; }
      catch (err) { if (err.name === 'AbortError') return; }
    }
    try {
      await navigator.clipboard.writeText(`${fact.text}\n${url}`);
      status.textContent = 'Copied. Paste it anywhere.';
    } catch (err) {
      status.textContent = `Copy this link: ${url}`;
    }
  }

  // Returns the facts left over for the strip below.
  function drawBanner(banner, facts) {
    // Fixed order plus a day count, so every fact gets a turn before any repeats.
    const now = new Date();
    const day = Math.floor(Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()) / 86400000);
    const order = shuffled(facts, 7);
    const wanted = new URLSearchParams(location.search).get('fact');
    const linked = order.findIndex(f => f.id === wanted);
    let at = linked >= 0 ? linked : day % order.length;
    const first = order[at];

    const kicker = el('p', 'fb-kicker');
    const big = el('p', 'fb-big');
    const text = el('p', 'fb-text');
    const words = el('div', 'fb-words');
    words.append(kicker, big, text);
    const shareBtn = el('button', 'fb-btn fb-primary', 'Share this fact');
    const nextBtn = el('button', 'fb-btn', 'Another one');
    shareBtn.type = nextBtn.type = 'button';
    const more = el('a', 'fb-more');
    const actions = el('div', 'fb-actions');
    actions.append(shareBtn, nextBtn, more);
    const status = el('p', 'fb-status');
    status.setAttribute('role', 'status');
    const copy = el('div', 'fb-copy');
    copy.append(words, actions, status);
    const spot = el('div', 'fb-spot');

    function draw(when) {
      const f = order[at];
      kicker.replaceChildren(el('b', null, when), ` ${f.label}`);
      big.textContent = f.big;
      text.textContent = f.text;
      more.textContent = `${f.more} →`;
      more.href = f.href;
      spot.replaceChildren(icon(f.icon, 'fb-icon'));
      status.textContent = '';
    }
    draw(linked >= 0 ? 'Shared fact' : 'Fact of the day');
    banner.replaceChildren(copy, spot);
    banner.removeAttribute('aria-busy');
    shareBtn.addEventListener('click', () => share(order[at], status));
    nextBtn.addEventListener('click', () => {
      words.setAttribute('aria-live', 'polite');
      at = (at + 1) % order.length;
      PWHL.updateUrl({ fact: null });
      draw('Bonus fact');
    });
    return facts.filter(f => f !== first);
  }

  window.homeFactTools = { el, icon, getJson, MONTHS, nf };

  window.homeFacts = function (mount, banner) {
    Promise.all([getJson('pwhl_origins_facts'), getJson('pwhl_team_oddities'), getJson('pwhl_career_quirks')])
      .then(([o, t, c]) => {
        const facts = [...originsFacts(o), ...teamFacts(t), ...playerFacts(c)];
        if (!facts.length) throw Error('no facts');
        const today = new Date();
        const rest = drawBanner(banner, facts);
        let order = shuffled(rest, today.getFullYear() * 400 + today.getMonth() * 32 + today.getDate());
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
            const top = el('div', 'dyk-top');
            top.append(icon(f.icon, 'fact-icon'), el('div', 'kicker', f.label));
            a.append(top, el('div', 'big', f.big), el('div', 'sub dyk-text', f.text));
            grid.append(a);
          }
          grid.scrollLeft = 0;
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
        banner.hidden = true;
        mount.replaceChildren(el('p', 'fact-note', 'Could not load the facts. The rest of the page still works.'));
      });
  };
})();
