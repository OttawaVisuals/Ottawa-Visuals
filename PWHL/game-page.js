// game.html?id=<game id>: score, oddest stat, unofficial award and shot replay.
// Data: data/json/games/<id>.json from scripts/build_game_pages.py. In every
// pair, index 0 is the away team and 1 the home team; home attacks right.
(function () {
  const byId = id => document.getElementById(id);
  const calm = window.matchMedia('(prefers-reduced-motion: reduce)');
  const PLAY_MS = 26000;   // a full game, not counting the pauses on goals
  const GOAL_PAUSE = 1100;
  const GLOW = 45;         // game seconds a new shot stays bright
  const MONTHS = ['January','February','March','April','May','June','July','August','September','October','November','December'];
  let G = null, at = 0, frame = 0, last = 0, hold = 0, ring = 0;

  const name = pid => G.players[pid] || 'Unknown player';
  const player = pid => plLink(G.players[pid] ? pid : '', name(pid), G.season);
  const color = side => teamColor(G.teams[side].code);
  const logo = side => PWHL.image((((META.teams_by_season || {})[G.season] || []).find(t => t.code === G.teams[side].code) || {}).logo, '', '', false);
  const periodOf = t => Math.max(1, Math.ceil(t / 1200));
  const periodName = p => p <= 3 ? ['1st', '2nd', '3rd'][p - 1] : p === 4 ? 'OT' : `OT${p - 3}`;
  const intoPeriod = t => t - (periodOf(t) - 1) * 1200;
  const clock = t => `${periodName(periodOf(t))} ${mmss(intoPeriod(t))}`;
  const iso = text => {  // "Tuesday, December 22, 2026" -> "2026-12-22"
    const m = /(\w+)\s+(\d+),\s*(\d{4})/.exec(text || '');
    return m ? `${m[3]}-${String(MONTHS.indexOf(m[1]) + 1).padStart(2, '0')}-${m[2].padStart(2, '0')}` : '';
  };
  const icon = key => `<span class="game-icon" aria-hidden="true"><svg viewBox="0 0 96 64" focusable="false"><use href="icon-concepts/awards.svg?v=awards-redraw-1#${key}"></use></svg></span>`;
  // n counts this game too, except in preseason, which is never a benchmark.
  const rarity = (o, thing) => {
    const pool = `${fmt(o.of)} regular-season and playoff games`;
    if (!o.n) return `None of ${pool} ${thing}.`;
    if (o.n === 1 && !G.preseason) return `None of the other ${fmt(o.of - 1)} regular-season and playoff games ${thing}.`;
    return `${o.n} of ${pool} ${thing}.`;
  };

  // ------------------------------------------------------------- top cards
  function renderHead() {
    const periods = Math.max(3, periodOf(G.end));
    const line = side => Array.from({ length: periods }, (_, i) => G.goals.filter(g => g.side === side && periodOf(g.t) === i + 1).length);
    const team = side => `<a class="game-team${G.won === side ? ' won' : ''}" href="${teamHref(G.teams[side].code, G.season)}">
      ${logo(side)}<span>${esc(G.teams[side].city)}</span><b>${G.final[side]}</b></a>`;
    const long = new Date(G.date + 'T12:00:00').toLocaleDateString('en-CA', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' });
    const place = (G.venue || '').split('|').map(s => s.trim()).filter(s => s && s !== 'NA').join(', ');
    const [away, home] = G.teams;
    const title = `${G.teams[G.won].city} ${G.final[G.won]}, ${G.teams[1 - G.won].city} ${G.final[1 - G.won]}`;
    document.title = `${title} (${shortDate(G.date)}) — Ottawa Visuals`;
    byId('game-head').innerHTML = `<h1 class="visually-hidden">${esc(title)}</h1>
      <div class="game-score">${team(0)}<span class="game-vs">at${G.extra ? `<small>${G.extra === 'SO' ? 'Shootout' : 'Overtime'}</small>` : ''}</span>${team(1)}</div>
      <p class="game-where">${[long, seasonName(G.season), place, G.crowd ? `${fmt(G.crowd)} fans` : ''].filter(Boolean).map(esc).join(' · ')}</p>
      <div class="table-scroll" tabindex="0" role="region" aria-label="Goals by period"><table class="tbl game-line">
        <thead><tr><th scope="col">Goals</th>${line(0).map((_, i) => `<th scope="col">${periodName(i + 1)}</th>`).join('')}${G.extra === 'SO' ? '<th scope="col">SO</th>' : ''}<th scope="col">Final</th></tr></thead>
        <tbody>${[0, 1].map(s => `<tr><th scope="row">${teamDot(G.teams[s].code)}${esc((s ? home : away).code)}</th>${line(s).map(n => `<td>${n}</td>`).join('')}${G.extra === 'SO' ? `<td>${G.shootout.filter(x => x[0] === s && x[2]).length}</td>` : ''}<td class="pts-cell">${G.final[s]}</td></tr>`).join('')}</tbody></table></div>`;
  }
  function renderFun() {
    const [top, ...rest] = G.odd;
    const far = 'went this far or further';
    byId('game-odd').innerHTML = `<span class="game-kicker">Oddest thing about this game</span>
      <div class="game-fun-top">${icon(top.icon)}<div><h2>${esc(top.title)}</h2><p class="game-big">${esc(top.text)}</p></div></div>
      <p class="game-rare">${rarity(top, far)}</p>
      ${rest.length ? `<div class="game-also"><b>Also odd</b><ul>${rest.map(o => `<li>${esc(o.text)} <span title="${esc(rarity(o, far))}">${o.n} of ${o.of} games</span></li>`).join('')}</ul></div>` : ''}`;
    const a = G.award;
    byId('game-award').hidden = !a;
    if (!a) return;
    byId('game-award').style.setProperty('--tc', color(a.side));
    byId('game-award').innerHTML = `<span class="game-kicker">Unofficial award of the night</span>
      <div class="game-fun-top">${icon(a.icon)}<div><h2>${esc(a.title)}</h2><p class="game-joke">${esc(a.joke)}</p></div></div>
      <div class="game-winner">${PWHL.image(a.photo, 'game-photo', '')}<div><b>${player(a.pid)}</b><span>${esc(G.teams[a.side].city)} · ${esc(a.text)}</span>
        ${a.with.length ? `<span>Shared with ${a.with.map(player).join(' and ')}</span>` : ''}</div></div>
      <p class="game-rare">${rarity(a, 'had a player do this or better')}</p>`;
  }

  // ---------------------------------------------------------------- replay
  function sized(canvas, ratio) {
    const w = canvas.clientWidth, h = Math.round(w * ratio), dpr = window.devicePixelRatio || 1;
    if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
      canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
      canvas.style.height = h + 'px';
    }
    const ctx = canvas.getContext('2d');
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    return { ctx, w, h };
  }
  function drawRink() {
    const { ctx, w, h } = sized(byId('replay-rink'), 0.43);
    const k = (w - 6) / 200, px = x => 3 + (x + 100) * k, py = y => h / 2 - y * k;
    const line = (x, c, width) => { ctx.strokeStyle = c; ctx.lineWidth = width; ctx.beginPath(); ctx.moveTo(px(x), py(-42.5)); ctx.lineTo(px(x), py(42.5)); ctx.stroke(); };
    const circle = (x, y, r, c) => { ctx.strokeStyle = c; ctx.beginPath(); ctx.arc(px(x), py(y), r * k, 0, Math.PI * 2); ctx.stroke(); };
    const board = cssVar('--line-2'), red = cssVar('--red'), blue = cssVar('--blue');
    ctx.save();
    ctx.beginPath(); ctx.roundRect(px(-100), py(42.5), 200 * k, 85 * k, 28 * k); ctx.clip();
    [0, 1].forEach(side => {  // tint the end each team attacks
      ctx.fillStyle = teamColorA(G.teams[side].code, 0.07);
      ctx.fillRect(side ? px(25) : px(-100), 0, 75 * k, h);
    });
    ctx.globalAlpha = 0.45;
    line(0, red, 2); line(-25, blue, 2); line(25, blue, 2); line(-89, red, 1); line(89, red, 1);
    ctx.lineWidth = 1;
    circle(0, 0, 15, blue);
    [-69, 69].forEach(x => [-22, 22].forEach(y => circle(x, y, 15, red)));
    [-1, 1].forEach(s => { ctx.strokeStyle = red; ctx.strokeRect(Math.min(px(89 * s), px(93 * s)), py(3), 4 * k, 6 * k); });
    ctx.restore();
    ctx.strokeStyle = board; ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.roundRect(px(-100), py(42.5), 200 * k, 85 * k, 28 * k); ctx.stroke();

    const small = w < 520, moving = at < G.end;
    G.shots.forEach(([t, side, x, y, goal]) => {
      if (x == null || t > at) return;
      const fresh = moving ? Math.max(0, 1 - (at - t) / GLOW) : 0;
      const r = (goal ? (small ? 5 : 7) : (small ? 3 : 4.5)) * (1 + 0.5 * fresh);
      ctx.beginPath(); ctx.arc(px(x), py(y), r, 0, Math.PI * 2);
      if (goal) {
        ctx.fillStyle = color(side); ctx.fill();
        ctx.strokeStyle = cssVar('--bg-2'); ctx.lineWidth = 1.5; ctx.stroke();
      } else {
        ctx.strokeStyle = teamColorA(G.teams[side].code, 0.7 + 0.3 * fresh);
        ctx.lineWidth = 1.5 + fresh; ctx.stroke();
      }
    });
    const scored = ring > 0 && G.goals.filter(g => g.t <= at).pop();
    const spot = scored && G.shots.find(s => s[4] && s[0] === scored.t && s[5] === scored.pid);
    if (spot && spot[2] != null) {  // a goal sends out a ring
      ctx.strokeStyle = teamColorA(G.teams[spot[1]].code, ring); ctx.lineWidth = 3;
      ctx.beginPath(); ctx.arc(px(spot[2]), py(spot[3]), 8 + 34 * (1 - ring), 0, Math.PI * 2); ctx.stroke();
    }
  }
  // Shot ticks above the slider: away on the top row, home on the bottom.
  function drawMarks() {
    const canvas = byId('replay-marks');
    const { ctx, w, h } = sized(canvas, 34 / Math.max(1, canvas.clientWidth));
    const px = t => 8 + t / G.end * (w - 16);  // the slider's thumb is 16px wide
    ctx.strokeStyle = cssVar('--line-2'); ctx.lineWidth = 1;
    for (let t = 1200; t < G.end; t += 1200) { ctx.beginPath(); ctx.moveTo(px(t), 0); ctx.lineTo(px(t), h); ctx.stroke(); }
    ctx.beginPath(); ctx.moveTo(px(0), h / 2); ctx.lineTo(px(G.end), h / 2); ctx.stroke();
    G.shots.forEach(([t, side, , , goal]) => {
      ctx.fillStyle = goal ? color(side) : teamColorA(G.teams[side].code, 0.5);
      if (goal) { ctx.beginPath(); ctx.arc(px(t), side ? h * 0.76 : h * 0.24, 5, 0, Math.PI * 2); ctx.fill(); }
      else ctx.fillRect(px(t) - 0.75, side ? h / 2 + 2 : h / 2 - 9, 1.5, 7);
    });
  }
  function describe(g) {
    const tags = g.tags.map(t => ({ PP: 'power play', SH: 'short-handed', EN: 'empty net', PS: 'penalty shot' })[t]);
    return `${name(g.pid)} scores for ${G.teams[g.side].city}${tags.length ? ` (${tags.join(', ')})` : ''}. ${G.teams[0].city} ${g.score[0]}, ${G.teams[1].city} ${g.score[1]}`;
  }
  function draw() {
    drawRink();
    const done = at >= G.end, goals = G.goals.filter(g => g.t <= at), latest = goals[goals.length - 1];
    const score = done ? G.final : latest ? latest.score : [0, 0];
    const shots = side => G.shots.filter(s => s[1] === side && s[0] <= at).length;
    const when = done ? `Final${G.extra ? ' / ' + G.extra : ''}` : clock(at);
    byId('replay-board').innerHTML = [0, 1].map(s => `<span class="replay-side${s ? ' home' : ''}" style="--tc:${color(s)}">${logo(s)}<span>${esc(G.teams[s].code)}<small>${shots(s)} shot${shots(s) === 1 ? '' : 's'} ${s ? '→' : '←'}</small></span><b>${score[s]}</b></span>`)
      .join(`<span class="replay-clock">${when}</span>`);
    const call = done && G.extra === 'SO' ? `${G.teams[G.won].city} won it in the shootout.` : latest && (done || at - latest.t < 240 || hold > 0) ? describe(latest) : '';
    if (byId('replay-call').textContent !== call) byId('replay-call').textContent = call;
    const scrub = byId('replay-scrub');
    scrub.value = String(Math.round(at));
    scrub.setAttribute('aria-valuetext', `${when}, ${G.teams[0].city} ${score[0]}, ${G.teams[1].city} ${score[1]}`);
    byId('replay-rink').setAttribute('aria-label', `Rink at ${when}: ${G.teams[0].city} shooting left, ${shots(0)} shots; ${G.teams[1].city} shooting right, ${shots(1)} shots.`);
    byId('replay-play').textContent = frame ? 'Pause' : done ? 'Play the game' : 'Continue';
  }
  function stop() { cancelAnimationFrame(frame); frame = 0; hold = 0; ring = 0; }
  function tick(time) {
    const passed = last ? Math.min(100, time - last) : 0;
    last = time;
    frame = requestAnimationFrame(tick);
    if (hold > 0) {
      hold -= passed;
      ring = calm.matches ? 0 : Math.max(0, hold / GOAL_PAUSE);
      if (!calm.matches) draw();
      return;
    }
    ring = 0;
    const next = Math.min(G.end, at + passed / PLAY_MS * 3600);
    const goal = G.goals.find(g => g.t > at && g.t <= next);
    const before = at;
    if (goal) { at = goal.t; hold = GOAL_PAUSE; } else at = next;
    if (at >= G.end && hold <= 0) { stop(); draw(); return; }
    // Reduced motion: one still picture per game minute and per goal.
    if (!calm.matches || goal || Math.floor(at / 60) !== Math.floor(before / 60)) draw();
  }
  function play(from) {
    stop();
    if (from != null) at = from;
    last = 0;
    frame = requestAnimationFrame(tick);
    draw();
  }
  function setupReplay() {
    const lost = G.shots.filter(s => s[2] == null).length;
    // Deep in the shooter's own end: nearly always a slip in the feed.
    const far = G.shots.filter(([, side, x]) => x != null && (side ? x < -25 : x > 25)).length;
    byId('replay-scrub').max = String(G.end);
    byId('replay-note').textContent = `${G.teams[0].city} shoots left, ${G.teams[1].city} right, all game long.`
      + (lost ? ` ${lost} shot${lost === 1 ? ' has' : 's have'} no recorded spot.` : '')
      + (far ? ` ${far} shot${far === 1 ? ' is' : 's are'} recorded at the far end, which may be a mistake in the league's data.` : '');
    at = G.end;
    byId('replay-play').addEventListener('click', () => {
      if (frame) { stop(); draw(); } else play(at >= G.end ? 0 : null);
    });
    byId('replay-scrub').addEventListener('input', e => { stop(); at = Number(e.target.value); draw(); });
    document.addEventListener('visibilitychange', () => { if (document.hidden && frame) { stop(); draw(); } });
    let width = 0;
    new ResizeObserver(([entry]) => {
      if (entry.contentRect.width === width) return;
      width = entry.contentRect.width; draw(); drawMarks();
    }).observe(byId('replay-rink'));
  }

  // --------------------------------------------------------------- details
  function renderDetails() {
    const goals = G.goals.map((g, i) => `<li style="--tc:${color(g.side)}">
      <button type="button" class="goal-jump" data-goal="${i}" aria-label="Replay the goal at ${clock(g.t)}">${clock(g.t)}</button>
      <span><b>${player(g.pid)}</b>${g.tags.map(t => ` <span class="txn-tag">${t}</span>`).join('')}<small>${g.a.length ? 'from ' + g.a.map(player).join(' and ') : 'unassisted'}</small></span>
      <span class="goal-score">${g.score[0]}–${g.score[1]}</span></li>`).join('');
    const rounds = G.shootout.map(([side, pid, goal]) => `<li style="--tc:${color(side)}"><span>${goal ? 'Goal' : 'Stopped'}</span><span>${player(pid)}</span><span>${esc(G.teams[side].code)}</span></li>`).join('');
    byId('game-goals').innerHTML = `<h2 class="card-title">Goals${goals ? ' · pick a time to replay it' : ''}</h2>
      ${goals ? `<ol class="goal-list">${goals}</ol>` : '<p class="note">No goals before the shootout.</p>'}
      ${rounds ? `<details class="chart-data"><summary>Shootout, ${G.shootout.length} shooters</summary><ol class="goal-list">${rounds}</ol></details>` : ''}`;
    byId('game-goals').querySelectorAll('[data-goal]').forEach(b => b.addEventListener('click', () => {
      play(Math.max(0, G.goals[b.dataset.goal].t - 90));
      byId('replay').scrollIntoView({ behavior: calm.matches ? 'auto' : 'smooth', block: 'center' });
    }));
    const rows = [['Shots on goal', G.sog], ['Hits', G.tape.hits], ['Blocked shots', G.tape.blk], ['Faceoffs won', G.tape.fow], ['Penalty minutes', G.tape.pim]];
    byId('game-tape').innerHTML = `<h2 class="card-title">Side by side</h2>
      <div class="tape-head"><span>${teamDot(G.teams[0].code)}${esc(G.teams[0].city)}</span><span>${esc(G.teams[1].city)} ${teamDot(G.teams[1].code)}</span></div>
      ${rows.map(([label, v]) => v ? `<div class="tape-row"><b>${v[0]}</b><span>${label}</span><b>${v[1]}</b>
        <i style="--a:${v[0] + v[1] ? 100 * v[0] / (v[0] + v[1]) : 50}%;--ca:${color(0)};--cb:${color(1)}"></i></div>`
        : `<div class="tape-row"><b>—</b><span>${label} not recorded</span><b>—</b></div>`).join('')}`;
    byId('game-method').innerHTML = `Oddities and awards are picked by rarity: each stat is compared with every regular-season and playoff game since 2024${G.preseason ? '; this was a preseason game, so it isn’t part of that count' : ''}. <a class="text-link" href="methodology.html">How it works</a>`;
  }
  function renderSteps(id) {
    const all = Object.values(GAMES).flat().map(g => ({ id: String(g.game_id), date: iso(g.date), label: `${g.away_code} at ${g.home_code}` }))
      .sort((a, b) => a.date.localeCompare(b.date) || a.id - b.id);
    const i = all.findIndex(g => g.id === id);
    const link = (g, text) => g ? `<a class="tab-btn" href="game.html?id=${encodeURIComponent(g.id)}" title="${esc(g.label)}, ${esc(shortDate(g.date))}">${text}</a>` : '';
    byId('game-steps').innerHTML = `${i > 0 ? link(all[i - 1], '← Earlier') : ''}${i >= 0 ? link(all[i + 1], 'Later →') : ''}<button type="button" class="tab-btn" id="game-random">Surprise me</button>`;
    byId('game-random').addEventListener('click', () => {
      const others = all.filter(g => g.id !== id);
      location.href = 'game.html?id=' + encodeURIComponent(others[Math.floor(Math.random() * others.length)].id);
    });
    return all.length ? all[all.length - 1].id : null;
  }

  PWHL.load(['meta', 'games']).then(() => {
    PWHL.fillHeader();
    let id = new URLSearchParams(location.search).get('id');
    if (!id) {  // plain game.html shows the newest game
      id = Object.values(GAMES).flat().sort((a, b) => iso(b.date).localeCompare(iso(a.date)) || b.game_id - a.game_id)[0].game_id;
      PWHL.updateUrl({ id });
    }
    renderSteps(String(id));
    if (!/^\d+$/.test(id)) throw new Error('Not a game id: ' + id);
    return fetch(`${DATA_BASE}games/${id}.json`).then(r => { if (!r.ok) throw new Error('game: HTTP ' + r.status); return r.json(); });
  }).then(data => {
    G = data;
    byId('app').hidden = false;
    renderHead(); renderFun(); renderDetails(); setupReplay();
    PWHL.onTheme(() => { renderHead(); renderFun(); renderDetails(); draw(); drawMarks(); });
  }).catch(PWHL.fail);
})();
