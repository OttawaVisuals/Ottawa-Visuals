// Season timeline for the two team shot maps on team.html. Shots arrive game by
// game; the game on now is bright, earlier shots fade and goals stay solid.
// Uses the page's CODE, teamGames(), drawTeamShotMap() and TEAM_SHOTS.
(function () {
  const byId = id => document.getElementById(id);
  const calm = window.matchMedia('(prefers-reduced-motion: reduce)');
  let sid = null, games = [], shots = [], at = 0, frame = 0, last = 0;  // at = games shown, 0..games.length

  function draw() {
    const whole = Math.floor(at), part = at - whole;
    const now = at < games.length ? games[Math.min(whole, games.length - 1)] : null;
    const order = new Map(games.map((g, i) => [Number(g.game_id), i]));
    const inGame = {};
    // How far into its own game each shot falls, so they appear in sequence.
    const shown = shots.filter(s => {
      const i = order.get(s[6]);
      if (i == null || i < whole) return true;
      if (i > whole) return false;
      const n = inGame[i] = (inGame[i] || 0) + 1;
      return n <= Math.ceil(part * now.shotCount);
    });
    const live = now && part > 0 ? { game: Number(now.game_id), part } : null;
    const label = seasonName(sid) + ' team shots, ';
    [['away', 'Away games · left', s => s[1] !== CODE], ['home', 'Home games · right', s => s[1] === CODE]].forEach(([side, title, keep]) => {
      const n = drawTeamShotMap(`team-${side}-shots`, shown.filter(keep), `${label}${side} games`, 'team-shot-note', live);
      byId(`team-${side}-title`).textContent = `${title} · ${fmt(n.shots)} shots / ${fmt(n.goals)} goals`;
    });
    const current = Math.min(games.length, Math.ceil(at));
    byId('shot-scrub').value = String(current);
    const g = at < games.length ? games[Math.max(0, current - 1)] : null;
    byId('shot-now').textContent = !g ? `All ${games.length} games`
      : `Game ${current || 1} of ${games.length} · ${g.day} ${g.home ? 'vs' : '@'} ${g.opp} · ${g.res === 'W' ? 'won' : 'lost'} ${g.gf}–${g.ga}${g.ot ? ' ' + g.ot : ''}`;
    byId('shot-scrub').setAttribute('aria-valuetext', byId('shot-now').textContent);
    byId('shot-play').textContent = frame ? 'Pause' : at < games.length ? 'Continue' : 'Play the season';
  }
  function stop() { cancelAnimationFrame(frame); frame = 0; }
  function tick(time) {
    // About 20 seconds for a full season, but never a blur or a crawl.
    const perGame = Math.max(450, Math.min(1100, 20000 / games.length));
    const step = last ? Math.min(100, time - last) / perGame : 0;
    last = time;
    const before = Math.floor(at);
    at = Math.min(games.length, at + step);
    if (at >= games.length) { stop(); draw(); return; }
    frame = requestAnimationFrame(tick);
    // Reduced motion: whole games at a time, nothing moving in between.
    if (!calm.matches) draw();
    else if (Math.floor(at) !== before) { const exact = at; at = Math.floor(at); draw(); at = exact; }
  }
  byId('shot-play').addEventListener('click', () => {
    if (frame) { stop(); draw(); return; }
    if (at >= games.length) at = 0;
    last = 0;
    frame = requestAnimationFrame(tick);
    draw();
  });
  byId('shot-scrub').addEventListener('input', e => { stop(); at = Number(e.target.value); draw(); });
  document.addEventListener('visibilitychange', () => { if (document.hidden && frame) { stop(); draw(); } });

  window.renderTeamShots = function (season) {
    stop();
    sid = season;
    shots = TEAM_SHOTS[sid].filter(s => s[0] === CODE);
    const count = {};
    shots.forEach(s => { count[s[6]] = (count[s[6]] || 0) + 1; });
    games = teamGames(sid).map(g => {
      const date = new Date(g.date.replace(/\s+/g, ' '));
      return { ...g, date, day: date.toLocaleDateString('en-CA', { month: 'short', day: 'numeric' }), shotCount: count[g.game_id] || 0 };
    }).sort((a, b) => a.date - b.date || a.game_id - b.game_id);
    at = games.length;
    byId('shot-player').hidden = games.length < 2;
    byId('shot-scrub').max = String(games.length);
    draw();
  };
})();
