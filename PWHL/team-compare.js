// "Against the league" on team.html: this club's place in the standings after
// every game date, and every club's results as a win-loss strip.
// Uses the page's CODE, GAMES and STANDINGS.
(function () {
  const RESULTS = {
    W: { name: 'win', color: '--green' },
    OW: { name: 'OT/SO win', color: '--green' },
    OL: { name: 'OT/SO loss', color: '--amber' },
    L: { name: 'loss', color: '--red' },
  };
  const POINTS = { W: 3, OW: 2, OL: 1, L: 0 };
  let view = 'rank';

  // Every game from both clubs' side, oldest first.
  function sides(sid) {
    return (GAMES[sid] || []).flatMap(g => {
      const day = new Date(g.date.replace(/\s+/g, ' '));
      return [[g.home_code, g.away_code, g.home_score, g.away_score, 'vs'], [g.away_code, g.home_code, g.away_score, g.home_score, '@']]
        .map(([team, opp, gf, ga, at]) => ({ team, opp, gf, ga, at, day, id: Number(g.game_id), ot: g.ot,
          res: (g.ot ? 'O' : '') + (gf > ga ? 'W' : 'L') }));
    }).sort((a, b) => a.day - b.day || a.id - b.id);
  }
  const dayText = d => d.toLocaleDateString('en-CA', { month: 'short', day: 'numeric' });
  const gameText = g => `${dayText(g.day)} ${g.at} ${g.opp}: ${RESULTS[g.res].name} ${g.gf}–${g.ga}`;

  // Points and place for every club after each game date.
  function race(sid, played, teams) {
    const total = Object.fromEntries(teams.map(t => [t.code, { pts: 0, rw: 0, gd: 0 }]));
    const days = [...new Set(played.map(g => +g.day))];
    const frames = days.map(day => {
      played.filter(g => +g.day === day).forEach(g => {
        const t = total[g.team];
        t.pts += POINTS[g.res]; t.rw += g.res === 'W'; t.gd += g.gf - g.ga;
      });
      const order = teams.map(t => t.code).sort((a, b) => total[b].pts - total[a].pts
        || total[b].rw - total[a].rw || total[b].gd - total[a].gd || a.localeCompare(b));
      return Object.fromEntries(order.map((code, i) => [code, { rank: i + 1, pts: total[code].pts }]));
    });
    // The league's own order settles today's ties.
    const last = frames[frames.length - 1];
    if (teams.every(t => t.rank && last[t.code].pts === t.pts)) teams.forEach(t => { last[t.code].rank = Number(t.rank); });
    return { days: days.map(d => new Date(d)), frames };
  }

  // Club codes at the right-hand end of each line, spread out where they'd overlap.
  const endLabels = { id: 'endLabels', afterDatasetsDraw(chart) {
    const { ctx, chartArea: area } = chart, gap = 14;
    const ends = chart.data.datasets.map((ds, i) => {
      const point = chart.getDatasetMeta(i).data.slice(-1)[0];
      return { code: ds.label, x: point.x, y: point.y };
    }).sort((a, b) => a.y - b.y || a.code.localeCompare(b.code));
    ends.forEach((e, i) => {
      const low = area.top + i * gap, high = area.bottom - (ends.length - 1 - i) * gap;
      e.labelY = Math.max(low, Math.min(high, e.y), i ? ends[i - 1].labelY + gap : -Infinity);
    });
    ctx.save();
    ctx.textBaseline = 'middle';
    ends.forEach(e => {
      const mine = e.code === CODE;
      ctx.strokeStyle = teamColorA(e.code, mine ? 1 : 0.5);
      ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(e.x + 6, e.y); ctx.lineTo(area.right + 14, e.labelY); ctx.stroke();
      ctx.fillStyle = cssVar(mine ? '--ink' : '--ink-2');
      ctx.font = `${mine ? 700 : 400} 12px Inter, sans-serif`;
      ctx.fillText(e.code, area.right + 17, e.labelY);
    });
    ctx.restore();
  } };

  function drawRace(sid, played, teams) {
    const { days, frames } = race(sid, played, teams);
    const mine = new Map(played.filter(g => g.team === CODE).map(g => [+g.day, g]));
    const today = days.map(d => mine.get(+d));
    const places = frames.map(f => f[CODE].rank);
    const best = Math.min(...places), worst = Math.max(...places);
    const when = place => dayText(days[places.lastIndexOf(place)]);
    document.getElementById('cmp-summary').textContent = best === worst
      ? `#${best} of ${teams.length} after every game date.`
      : `${sid === META.current_season_id ? 'Now' : 'Finished'} #${places[places.length - 1]} of ${teams.length}. Highest: #${best} (last on ${when(best)}). Lowest: #${worst} (last on ${when(worst)}).`;
    destroyChart('chart-t-race');
    const datasets = teams.map(t => {
      const own = t.code === CODE;
      return { label: t.code, data: frames.map(f => f[t.code][view]), clip: 10, order: own ? 0 : 1,
        borderColor: own ? teamColor(t.code) : teamColorA(t.code, 0.45), borderWidth: own ? 3.5 : 1.5, borderJoinStyle: 'round',
        pointRadius: own ? today.map(g => g ? 5 : 0) : 0, pointHoverRadius: own ? 7 : 4, pointHitRadius: 8,
        pointBackgroundColor: own ? today.map(g => g ? cssVar(RESULTS[g.res].color) : 'transparent') : teamColor(t.code),
        pointBorderColor: cssVar('--bg-2'), pointBorderWidth: own ? 1.5 : 0 };
    });
    const ticks = { color: cssVar('--ink-3'), font: { size: 12 } };
    trackChart(new Chart(document.getElementById('chart-t-race').getContext('2d'), {
      type: 'line',
      data: { labels: days.map(dayText), datasets },
      plugins: [endLabels],
      options: baseOptions({
        layout: { padding: { right: 50, top: 8 } },
        interaction: { mode: 'nearest', intersect: false },
        plugins: { legend: { display: false }, tooltip: { callbacks: {
          label: c => { const f = frames[c.dataIndex][c.dataset.label]; return `${c.dataset.label}: #${f.rank}, ${f.pts} points`; },
          afterLabel: c => c.dataset.label === CODE && today[c.dataIndex] ? gameText(today[c.dataIndex]) : '',
        } } },
        scales: {
          x: { ticks: { ...ticks, maxRotation: 0, autoSkipPadding: 14 }, grid: { display: false } },
          y: view === 'rank'
            ? { reverse: true, min: 1, max: teams.length, ticks: { ...ticks, stepSize: 1, autoSkip: false, callback: v => '#' + v }, grid: { color: cssVar('--line') } }
            : { beginAtZero: true, ticks: { ...ticks, precision: 0 }, grid: { color: cssVar('--line') } },
        },
      }),
    }));
  }

  function drawStrips(played, teams) {
    const byTeam = Object.fromEntries(teams.map(t => [t.code, played.filter(g => g.team === t.code)]));
    const longest = Math.max(...teams.map(t => byTeam[t.code].length));
    document.getElementById('cmp-strips').innerHTML = teams.map(t => {
      const games = byTeam[t.code], count = r => games.filter(g => g.res === r).length;
      const record = `${count('W') + count('OW')}-${count('L')}-${count('OL')}`;
      return `<a class="cmp-row${t.code === CODE ? ' mine' : ''}" href="${teamHref(t.code)}"${t.code === CODE ? ' aria-current="page"' : ''}
          aria-label="${esc(t.name)}: ${record}, ${games.length} games">
        <span class="cmp-team">${PWHL.image(t.logo)}${esc(t.code)}</span>
        <span class="cmp-games" style="--n:${longest}">${games.map(g => `<i class="${g.res}" title="${esc(gameText(g))}"></i>`).join('')}</span>
        <span class="cmp-record">${record}</span></a>`;
    }).join('');
  }

  window.renderCompare = function (sid) {
    const section = document.getElementById('compare-section');
    const codes = new Set((GAMES[sid] || []).flatMap(g => [g.home_code, g.away_code]));
    const teams = (STANDINGS[sid] || []).filter(t => codes.has(t.code)).slice().sort((a, b) => a.rank - b.rank);
    section.style.display = teams.some(t => t.code === CODE) ? '' : 'none';
    if (section.style.display) return;
    const played = sides(sid).filter(g => teams.some(t => t.code === g.team));
    // Playoff clubs meet in series, so there's no table to climb.
    const playoffs = PWHL.seasonInfo(sid).part === 'playoffs';
    document.getElementById('cmp-race').style.display = playoffs ? 'none' : '';
    document.getElementById('cmp-grid').classList.toggle('grid-2', !playoffs);
    if (playoffs) {
      destroyChart('chart-t-race');
      document.getElementById('cmp-summary').textContent = 'Every playoff game, club by club.';
    }
    else drawRace(sid, played, teams);
    drawStrips(played, teams);
  };
  PWHL.tabs(document.getElementById('cmp-tabs'), 'view', v => { view = v; renderCompare(currentSeasonId); });
})();
