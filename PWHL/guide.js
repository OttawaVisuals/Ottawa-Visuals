// New fan guide: the small try-it demos, plus today's playoff picture.
// The rules themselves are plain text in guide.html, so they show without data.
(function () {
  const byId = id => document.getElementById(id);

  // Buttons that act as one choice. onPick(value) runs now and on each change.
  function choice(box, options, onPick) {
    box.innerHTML = options.map(([value, label], i) => `<button type="button" class="tab-btn${i ? '' : ' active'}" aria-pressed="${!i}" data-value="${esc(value)}">${esc(label)}</button>`).join('');
    box.addEventListener('click', event => {
      const button = event.target.closest('button');
      if (!button) return;
      box.querySelectorAll('button').forEach(b => { b.classList.toggle('active', b === button); b.setAttribute('aria-pressed', b === button); });
      onPick(button.dataset.value);
    });
    onPick(options[0][0]);
  }

  // ---------------------------------------------------------------- points
  const ENDINGS = {
    REG: { win: 3, lose: 0, text: 'Winning in 60 minutes is worth the most, so teams keep pushing late in a tied game.' },
    OT: { win: 2, lose: 1, text: 'The first goal in overtime wins. The loser still keeps a point for being tied after 60 minutes.' },
    SO: { win: 2, lose: 1, text: 'Players take turns alone against the goalie. It counts the same as an overtime win.' },
  };
  let played = [], ending = 'REG';
  function drawPoints(key = ending) {
    ending = key;
    const e = ENDINGS[key];
    byId('points-win').textContent = e.win;
    byId('points-lose').textContent = e.lose;
    const g = played.filter(x => (x.ot || 'REG') === key).pop();
    let example = '';
    if (g) {
      const home = g.home_score > g.away_score;
      const [w, l] = home ? [g.home, g.away] : [g.away, g.home];
      example = ` Latest example: <a class="inline" href="${gameHref(g.game_id)}">${esc(w)} ${Math.max(g.home_score, g.away_score)}, ${esc(l)} ${Math.min(g.home_score, g.away_score)}</a>.`;
    }
    byId('points-text').innerHTML = e.text + example;
  }

  // ------------------------------------------------------------- one game
  const PERIODS = [['1st period', '20 minutes'], ['2nd period', '20 minutes'], ['3rd period', '20 minutes']];
  const GAMES_LIKE = {
    regular: { extra: [['Overtime', '5 minutes, 3 skaters each. First goal wins'], ['Shootout', '5 shots each, then one at a time until someone wins']],
      text: 'Teams have five skaters and a goalie on the ice. The dashed blocks are only played if the game is tied.' },
    playoffs: { extra: [['Overtime', '20 minutes, 5 skaters each. First goal wins'], ['More overtime', 'As many 20-minute periods as it takes']],
      text: `There are no shootouts in the playoffs. The longest so far: <a class="inline" href="${gameHref('199')}">Montréal beat Ottawa</a> in the fourth overtime in May 2025.` },
  };
  function drawGame(kind) {
    const li = (extra) => ([title, text]) => `<li${extra ? ' class="extra"' : ''}><b>${title}</b><span>${text}</span></li>`;
    byId('game-strip').innerHTML = PERIODS.map(li(false)).join('') + GAMES_LIKE[kind].extra.map(li(true)).join('');
    byId('game-strip-text').innerHTML = GAMES_LIKE[kind].text;
  }

  // ------------------------------------------------------------ jailbreak
  let free = false;
  function drawJail() {
    const dot = c => `<i class="${c}"></i>`;
    byId('jail-ice').innerHTML = dot('').repeat(4) + dot(free ? '' : 'boxed') + '<em>vs</em>' + dot('other').repeat(5);
    byId('jail-ice').setAttribute('aria-label', free ? 'Five skaters against five' : 'Four skaters against five, with one player in the penalty box');
    byId('jail-clock').textContent = free ? '0:00' : '1:24';
    byId('jail-text').textContent = free ? 'Goal! The penalty is over and it is five against five again.'
      : 'Your team is one player short, with 1:24 left on the penalty.';
    byId('jail-button').textContent = free ? 'Start again' : 'Score a goal anyway';
  }

  // ------------------------------------------------------------- playoffs
  const n = v => Number(v) || 0;
  // The league's order. Head-to-head points (its fifth step) are not in this
  // file, so a tie that deep falls through to goal difference.
  const order = (a, b) => n(b.pts) - n(a.pts) || n(a.gp) - n(b.gp) || n(b.w) - n(a.w)
    || n(b.w) + n(b.otw) - n(a.w) - n(a.otw)
    || n(b.w) + n(b.otw) + n(b.sow) - n(a.w) - n(a.otw) - n(a.sow)
    || n(b.gf) - n(b.ga) - n(a.gf) + n(a.ga) || n(b.gf) - n(a.gf);
  const picks = {};

  function team(t, season) {
    return `<span>${teamLogo(season, t.code)}${esc(t.name)}</span>`;
  }
  const pending = text => `<span class="pending">${esc(text)}</span>`;
  const match = (a, b) => `<div class="match">${a}${b}</div>`;

  function drawBracket(confs, season) {
    const city = t => ((META.teams_by_season[season] || []).find(x => x.code === t.code) || {}).city || t.name;
    const first = confs.map(([name, t]) => {
      const pick = t[picks[name]], other = t[picks[name] === 2 ? 3 : 2];
      return match(team(t[0], season), team(pick, season)) + match(team(t[1], season), team(other, season));
    }).join('');
    const round = (title, sub, games) => `<div class="round"><h3>${title}<small>${sub}</small></h3><div class="round-games">${games}</div></div>`;
    byId('guide-bracket').innerHTML =
      round('First round', 'Best of 3: first to 2 wins', first)
      + round('Conference finals', 'Best of 5: first to 3 wins', confs.map(([name, t]) => match(pending(`${city(t[0])} or ${city(t[picks[name]])}`), pending(`${city(t[1])} or ${city(t[picks[name] === 2 ? 3 : 2])}`))).join(''))
      + round('Walter Cup Finals', 'Best of 5: first to 3 wins', match(pending(`${confs[0][0]} champion`), pending(`${confs[1][0]} champion`)));
  }

  function drawPlayoffs() {
    const season = META.current_season_id;
    const conf = {};
    ((ELO && ELO.season_id === season && ELO.teams) || []).forEach(t => { if (t.conference) conf[t.team_id] = t.conference; });
    const rows = (STANDINGS[season] || []).filter(t => conf[t.team_id]).sort(order);
    const confs = ['East', 'West'].map(name => [name, rows.filter(t => conf[t.team_id] === name)]);
    if (confs.some(([, t]) => t.length < 5)) return;
    const done = rows.every(t => n(t.gp) >= 30);
    let fav = null;
    try { fav = localStorage.getItem('pwhl-fav-team'); } catch (e) {}

    byId('today-title').textContent = done ? 'The final seeds' : 'If the playoffs started today';
    byId('today-text').textContent = done ? 'The top four in each conference made it.'
      : 'The top four in each conference are in. Teams have played different numbers of games, so this moves around a lot.';
    byId('guide-confs').innerHTML = confs.map(([name, t]) => `<div class="card">
      <div class="card-title">${name}ern Conference</div>
      <ol class="seed-list">${t.map((x, i) => `<li class="${i === 4 ? 'cut ' : ''}${i > 3 ? 'out ' : ''}${x.code === fav ? 'fav' : ''}">
        <b>${i + 1}</b>${teamLogo(season, x.code)}<a href="${teamHref(x.code, season)}">${esc(x.name)}</a>
        <span class="pts"><b>${n(x.pts)}</b> pts, ${n(x.gp)} GP</span></li>`).join('')}</ol>
      <div class="picker"><b>You run ${esc(t[0].name)}. Who do you want to play?</b><div class="tabs" role="group" aria-label="${esc(t[0].name)}'s opponent" data-conf="${name}"></div></div>
    </div>`).join('');
    byId('today').hidden = false;
    confs.forEach(([name]) => { picks[name] = 3; });
    confs.forEach(([name, t]) => choice(document.querySelector(`[data-conf="${name}"]`),
      [[3, `4th: ${t[3].name}`], [2, `3rd: ${t[2].name}`]],
      value => { picks[name] = Number(value); drawBracket(confs, season); }));
  }

  // ----------------------------------------------------------------- start
  choice(byId('points-tabs'), [['REG', 'In 60 minutes'], ['OT', 'In overtime'], ['SO', 'In a shootout']], drawPoints);
  choice(byId('game-tabs'), [['regular', 'Regular season'], ['playoffs', 'Playoffs']], drawGame);
  byId('jail-button').addEventListener('click', () => { free = !free; drawJail(); });
  drawJail();
  PWHL.load(['meta', 'standings', 'elo', 'games']).then(() => {
    PWHL.fillHeader();
    // The file is in game-number order, which is not always date order.
    played = (GAMES[META.current_season_id] || []).slice().sort((a, b) => Date.parse(a.date) - Date.parse(b.date));
    drawPoints();
    const extra = played.filter(g => g.ot).length;
    if (played.length >= 10) byId('extra-share').textContent = `This season, ${extra} of ${played.length} games have gone past 60 minutes.`;
    drawPlayoffs();
    PWHL.onTheme(() => PWHL.fillHeader());
  }).catch(PWHL.fail);
})();
