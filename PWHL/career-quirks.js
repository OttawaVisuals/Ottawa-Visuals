// "Career quirks" cards for players.html, from data/json/pwhl_career_quirks.json.
// DOM calls and textContent only; the data never goes through innerHTML.
(function () {
  const nf = new Intl.NumberFormat('en-CA');

  function el(tag, cls, text) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function link(p) {
    const a = el('a', 'fact-player', p.name);
    a.href = `player.html?id=${encodeURIComponent(p.id)}`;
    return a;
  }
  function card(title, lead) {
    const c = el('article', 'card fact-card');
    c.append(el('h3', 'fact-card-title', title));
    if (lead) c.append(el('p', 'fact-lead', lead));
    return c;
  }
  function list(items) {
    const ul = el('ul', 'fact-list');
    items.forEach(build => {
      const li = el('li');
      build(li);
      ul.append(li);
    });
    return ul;
  }
  const row = (p, ...rest) => li => {
    li.append(link(p));
    rest.forEach(r => li.append(typeof r === 'string' ? document.createTextNode(r) : r));
  };
  const fmtDate = iso => new Date(iso + 'T12:00:00').toLocaleDateString('en-CA', {year: 'numeric', month: 'short', day: 'numeric'});

  window.careerQuirks = function (d, mount) {
    const cards = [];

    let c = card('Club-hoppers', `${d.club_hoppers_total} players have suited up for three or more clubs.`);
    c.append(list(d.club_hoppers.slice(0, 6).map(p => row(p, ` · ${p.clubs} clubs: ${p.path}`))));
    cards.push(c);

    if (d.boomerangs_total) {
      c = card('Boomerangs', 'Left a club, then came back to it.');
      c.append(list(d.boomerangs.slice(0, 6).map(p => row(p, ` · ${p.path}`))));
      cards.push(c);
    }

    c = card('Away for years', `Longest gaps between games for players who came back (${d.layoffs.length} over a year).`);
    c.append(list(d.layoffs.slice(0, 5).map(p => row(p, ` · ${nf.format(p.days)} days, ${fmtDate(p.from_date)} to ${fmtDate(p.to_date)}`))));
    cards.push(c);

    c = card('Ever-present', `${d.ever_present.count} players appeared in all three full regular seasons (${d.ever_present.seasons.map(s => s.replace(' Regular Season', '')).join(', ')}).`);
    c.append(list(d.ever_present.players.slice(0, 5).map(p => row(p, ` · ${p.games} career games`))));
    cards.push(c);

    c = card('One-club ironwomen', 'Most games for a single club, three or more regular seasons.');
    c.append(list(d.one_club_ironwomen.map(p => row(p, ` · ${p.games} games, ${p.club}`))));
    cards.push(c);

    c = card('Oldest to play', 'Age at their most recent game.');
    c.append(list(d.oldest.map(p => row(p, ` · ${p.age} (${p.club})`))));
    c.append(el('h4', 'fact-sub', 'Youngest to debut'));
    c.append(list(d.youngest.slice(0, 3).map(p => row(p, ` · ${p.age} (${p.club})`))));
    cards.push(c);

    c = card('One-game wonders', `${d.one_game.count} players played exactly one game and haven't dressed since.`);
    c.append(list(d.one_game.recent.map(p => row(p, ` · ${fmtDate(p.date)} (${p.club})`))));
    cards.push(c);

    const grid = el('div', 'fact-grid');
    grid.append(...cards);
    mount.replaceChildren(grid, el('p', 'fact-note', `${d.scope} ${d.players} players. Clubs follow the team on each game-log row, so a mid-season trade counts as a new club.`));
  };
})();
