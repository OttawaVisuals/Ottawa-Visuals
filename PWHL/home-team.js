// "Pick your team" on pwhl.html. Remembers one club on this device, puts the page in
// its colours (--team) and shows oddities about its current roster. Uses the helpers
// that home-facts.js exposes, plus META, STANDINGS, GAMES and ELO from pwhl-core.js.
(function () {
  const KEY = 'pwhl-fav-team';
  const { el, icon, getJson, MONTHS, nf } = window.homeFactTools;
  const root = document.documentElement;
  let mount, teams = [], season = null, onPick = () => {};

  try { PWHL.favTeam = localStorage.getItem(KEY) || null; } catch (e) { PWHL.favTeam = null; }

  // Team colour is decoration only; links and text keep the theme's own colours.
  function paint() {
    const code = PWHL.favTeam;
    root.toggleAttribute('data-team', !!code);
    if (!code) { root.style.removeProperty('--team'); root.style.removeProperty('--on-team'); return; }
    const color = teamColor(code);
    root.style.setProperty('--team', color);
    root.style.setProperty('--on-team', pwhlLuminance(color) > 0.18 ? '#15181E' : '#FFFFFF');
  }
  paint();

  // Roster-wide numbers where being first or last in the league is worth a brag.
  const RECORDS = [
    ['local_players', 1, 'Most homegrown', 'origins', t => `${t.local_players} locals`, t => `${t.local_players} players grew up within 100 km of the home arena, the most in the league.`],
    ['avg_age', 1, 'Oldest roster', 'cake', t => `${t.avg_age} years`, t => `Average age is ${t.avg_age}, the oldest in the league.`],
    ['avg_age', -1, 'Youngest roster', 'cake', t => `${t.avg_age} years`, t => `Average age is ${t.avg_age}, the youngest in the league.`],
    ['avg_home_km', 1, 'Farthest-flung roster', 'travel', t => `${nf.format(t.avg_home_km)} km`, t => `The average player is ${nf.format(t.avg_home_km)} km from home, the farthest in the league.`],
    ['avg_home_km', -1, 'Closest to home', 'travel', t => `${nf.format(t.avg_home_km)} km`, t => `The average player is ${nf.format(t.avg_home_km)} km from home, the closest in the league.`],
    ['outside_na_pct', 1, 'Most international', 'origins', t => `${t.outside_na_pct}%`, t => `${t.outside_na_pct}% of the roster comes from outside North America, the most in the league.`],
    ['lefty_pct', 1, 'Leftiest team', 'awards:trigger', t => `${t.lefty_pct}% lefties`, t => `${t.lefty_pct}% of skaters shoot left, the most in the league.`],
    ['lefty_pct', -1, 'Rightiest team', 'awards:trigger', t => `${t.lefty_pct}% lefties`, t => `Only ${t.lefty_pct}% of skaters shoot left, the fewest in the league.`],
    ['avg_height_in', 1, 'Tallest team', 'players', t => feet(t.avg_height_in), t => `Average height is ${feet(t.avg_height_in)}, the tallest in the league.`],
    ['avg_height_in', -1, 'Shortest team', 'players', t => feet(t.avg_height_in), t => `Average height is ${feet(t.avg_height_in)}, the shortest in the league.`],
  ];
  function feet(inches) {
    const n = Math.round(inches);
    return `${Math.floor(n / 12)}'${n % 12}"`;
  }

  function oddities(t, league) {
    const out = [];
    const add = (label, big, text, pic) => out.push({ label, big, text, icon: pic });
    for (const [key, dir, label, pic, big, text] of RECORDS) {
      const values = league.map(x => x[key]).filter(v => v != null);
      const best = dir > 0 ? Math.max(...values) : Math.min(...values);
      if (t[key] === best && values.filter(v => v === best).length === 1) add(label, big(t), text(t), pic);
    }
    out.splice(2);
    const names = t.top_first_name;
    if (names) add('Say it twice', `${names.count} × ${names.name}`, `${names.count} players answer to ${names.name}.`, 'teams');
    const day = t.shared_birthdays[0];
    if (day) {
      const who = day.players;
      add('One cake is enough', `${MONTHS[day.month - 1]} ${day.day}`, `${who.slice(0, -1).join(', ')} and ${who[who.length - 1]} share a birthday.`, 'cake');
    }
    if (t.farthest_home) add('Longest trip home', `${nf.format(t.farthest_home.km)} km`, `${t.farthest_home.name} is the farthest from home: ${t.farthest_home.place}.`, 'origins');
    if (t.oldest && t.youngest) add('Generation gap', `${(t.oldest.age - t.youngest.age).toFixed(1)} years`, `${t.oldest.name} was ${t.oldest.age} when the season started. ${t.youngest.name} was ${t.youngest.age}.`, 'cake');
    if (t.tallest && t.shortest) add('Tall and small', `${t.shortest.height} to ${t.tallest.height}`, `${t.shortest.name} is ${t.shortest.height}. ${t.tallest.name} is ${t.tallest.height}.`, 'players');
    if (t.countries > 1) add('Passport check', `${t.countries} countries`, `Players come from ${t.countries} different countries.`, 'travel');
    if (t.local_players && !out.some(f => f.label === 'Most homegrown')) add('Hometown crew', `${t.local_players} ${t.local_players === 1 ? 'local' : 'locals'}`, 'Grew up within 100 km of the home arena.', 'origins');
    if (t.jersey_range) add('By the numbers', `${t.jersey_range[0]} to ${t.jersey_range[1]}`, 'The lowest and highest jersey numbers on the roster.', 'teams');
    return out.slice(0, 6);
  }

  function ordinal(n) {
    const tail = n % 100 > 10 && n % 100 < 14 ? 'th' : ({ 1: 'st', 2: 'nd', 3: 'rd' })[n % 10] || 'th';
    return `${n}${tail}`;
  }
  function nextGame(code) {
    const today = new Date().toLocaleDateString('en-CA', { timeZone: 'America/Toronto' });
    const played = new Set(Object.values(GAMES).flat().map(g => String(g.game_id)));
    const g = ((ELO && ELO.upcoming) || []).find(x => x.date >= today && !played.has(String(x.game_id)) && !window.gameCalendar.over(x) && (x.home === code || x.away === code));
    if (!g) return '';
    const other = teams.find(t => t.code === (g.home === code ? g.away : g.home));
    const cal = window.gameCalendar;
    const day = cal.date(g);
    const when = day === cal.today(g) ? 'today'
      : new Date(day + 'T12:00:00Z').toLocaleDateString('en-CA', { weekday: 'short', month: 'short', day: 'numeric', timeZone: 'UTC' });
    return `Next: ${g.home === code ? 'home to' : 'away at'} ${other ? other.city : ''}, ${when}${g.start ? ', ' + cal.time(g) : ''}`;
  }

  function panel(team) {
    const box = el('div', 'tp-panel');
    const card = el('div', 'tp-card');
    const logo = el('img', 'tp-logo');
    logo.src = team.logo || PWHL.IMAGE_FALLBACK;
    logo.alt = '';
    const row = (STANDINGS[META.current_season_id] || []).find(t => t.code === team.code);
    const text = el('div', 'tp-about');
    text.append(el('h3', 'tp-name', team.name));
    if (row && row.rank) text.append(el('p', null, `${ordinal(row.rank)} place, ${row.pts || 0} points in ${row.gp} games`));
    const next = nextGame(team.code);
    if (next) text.append(el('p', null, next));
    const link = el('a', 'text-link', 'Full team page →');
    link.href = teamHref(team.code, META.current_season_id);
    text.append(link);
    card.append(logo, text);
    box.append(card);
    const stats = season && season.teams[team.code];
    if (stats) {
      const grid = el('div', 'fact-tiles dyk-grid tp-facts');
      for (const f of oddities(stats, Object.values(season.teams))) {
        const tile = el('div', 'fact-tile dyk-tile');
        const top = el('div', 'dyk-top');
        top.append(icon(f.icon, 'fact-icon'), el('div', 'kicker', f.label));
        tile.append(top, el('div', 'big', f.big), el('div', 'sub dyk-text', f.text));
        grid.append(tile);
      }
      box.append(grid);
    } else box.append(el('p', 'fact-note', 'No roster oddities for this team yet.'));
    return box;
  }

  function draw(message) {
    const picked = teams.find(t => t.code === PWHL.favTeam);
    const row = el('div', 'tp-teams');
    row.setAttribute('role', 'group');
    row.setAttribute('aria-label', 'Pick your team');
    for (const t of teams) {
      const b = el('button', 'tp-btn');
      b.type = 'button';
      b.dataset.code = t.code;
      b.title = t.name;
      b.setAttribute('aria-label', t.name);
      b.setAttribute('aria-pressed', String(t === picked));
      b.style.setProperty('--tc', teamColor(t.code));
      const img = el('img');
      img.src = t.logo || PWHL.IMAGE_FALLBACK;
      img.alt = '';
      b.append(img, el('span', null, t.code));
      b.addEventListener('click', () => pick(t === picked ? null : t.code));
      row.append(b);
    }
    const status = el('p', 'visually-hidden');
    status.setAttribute('role', 'status');
    const parts = [row, status];
    if (picked) {
      const clear = el('button', 'fact-tab tp-clear', 'Back to regular colours');
      clear.type = 'button';
      clear.addEventListener('click', () => pick(null));
      parts.push(panel(picked), clear);
    }
    mount.replaceChildren(...parts);
    // Filled in after it is on the page, so screen readers announce it.
    if (message) setTimeout(() => { status.textContent = message; }, 100);
  }

  function pick(code) {
    const last = PWHL.favTeam;
    PWHL.favTeam = code;
    try { code ? localStorage.setItem(KEY, code) : localStorage.removeItem(KEY); } catch (e) {}
    paint();
    const team = teams.find(t => t.code === code);
    draw(team ? `Page is now in ${team.name} colours.` : 'Back to regular colours.');
    // The buttons were rebuilt, so put keyboard focus back where it was.
    const btn = mount.querySelector(`[data-code="${code || last}"]`);
    if (btn) btn.focus({ preventScroll: true });
    onPick();
  }

  // Call once META, STANDINGS, GAMES and ELO are loaded.
  window.homeTeam = function (target, changed) {
    mount = target;
    onPick = changed;
    teams = (META.teams_by_season[META.current_season_id] || []).filter(t => t.code !== 'TBD')
      .slice().sort((a, b) => a.city.localeCompare(b.city));
    if (PWHL.favTeam && !teams.some(t => t.code === PWHL.favTeam)) { PWHL.favTeam = null; paint(); }
    draw();
    getJson('pwhl_team_oddities')
      .then(d => { season = d.seasons[META.current_season_id] || null; draw(); })
      .catch(err => console.error(err));
    PWHL.onTheme(() => { paint(); draw(); });
  };
})();
