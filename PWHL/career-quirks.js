// "Career quirks" cards for players.html, from data/json/pwhl_career_quirks.json.
// Each quirk is a small picture: faces, club logos, bars and timelines.
// DOM calls and textContent only; the data never goes through innerHTML.
(function () {
  const nf = new Intl.NumberFormat('en-CA');
  const DAY = 86400000;

  function el(tag, cls, ...children) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    n.append(...children.filter(c => c != null));
    return n;
  }
  const at = iso => new Date(iso + 'T12:00:00');
  const fmtDate = iso => at(iso).toLocaleDateString('en-CA', { year: 'numeric', month: 'short', day: 'numeric' });

  window.careerQuirks = function (d, mount, photos) {
    const logos = {};  // code -> newest logo
    Object.keys(META.teams_by_season).sort((a, b) => a - b).forEach(sid =>
      META.teams_by_season[sid].forEach(t => { if (t.logo) logos[t.code] = t; }));

    function image(url, cls, alt = '') {
      const img = el('img', cls);
      img.setAttribute('data-pwhl-image', '');
      img.loading = 'lazy';
      img.alt = alt;
      if (!url) { img.setAttribute('data-pwhl-fallback', 'true'); img.classList.add('pwhl-image-fallback'); }
      img.src = url || PWHL.IMAGE_FALLBACK;
      return img;
    }
    const face = p => image(photos.get(String(p.id)), 'player-photo cq-face');
    const club = code => {
      if (!logos[code]) return el('span', 'cq-code', code);
      const img = image(logos[code].logo, 'cq-club', code);
      img.title = logos[code].name;
      return img;
    };
    const path = text => {
      const span = el('span', 'cq-path');
      text.split(' → ').forEach((code, i) => span.append(...(i ? [el('span', 'cq-arrow', '→')] : []), club(code)));
      return span;
    };
    function link(p) {
      const a = el('a', 'fact-player', p.name);
      a.href = playerHref(p.id);
      return a;
    }
    function card(title, lead, ...body) {
      return el('article', 'card fact-card cq-card', el('h3', 'fact-card-title', title), el('p', 'fact-lead', lead), ...body);
    }
    const list = items => el('ul', 'cq-list', ...items);
    // A face with a name and one line under it.
    const portrait = (p, ...under) => el('li', 'cq-portrait', face(p), link(p), el('span', 'cq-sub', ...under));

    // Ages: how many players of each age, with the two ends as faces.
    function ages() {
      const count = d.ages.count, keys = Object.keys(count).map(Number);
      const from = Math.min(...keys), to = Math.max(...keys), top = Math.max(...Object.values(count));
      const bars = el('div', 'cq-ages');
      bars.setAttribute('role', 'img');
      bars.setAttribute('aria-label', `Players by age in ${d.ages.season}: ` + keys.map(a => `${a}: ${count[a]}`).join(', '));
      for (let a = from; a <= to; a++) {
        const n = count[a] || 0;
        const bar = el('i'), column = el('span', a === d.ages.median ? 'mid' : '', el('b', '', n ? String(n) : ''), bar, el('small', '', String(a)));
        bar.style.height = `${100 * n / top}%`;
        column.title = `Age ${a}: ${n} player${n === 1 ? '' : 's'}`;
        bars.append(column);
      }
      const end = (title, people) => el('div', '', el('h4', 'fact-sub', title), list(people.slice(0, 3).map(p =>
        portrait(p, `${p.age} · `, club(p.club)))));
      const ends = el('div', 'cq-ends', end('Youngest to debut', d.youngest), end('Oldest to play', d.oldest));
      ends.querySelectorAll('.cq-list').forEach(l => l.classList.add('cq-faces'));
      return card('From rookies to veterans', `Players by age in ${d.ages.season}. The middle player is ${d.ages.median}.`, bars, ends);
    }

    function hoppers() {
      return card('Club-hoppers', `${d.club_hoppers_total} players have suited up for three or more clubs.`,
        list(d.club_hoppers.slice(0, 6).map(p => el('li', 'cq-row', face(p), link(p), path(p.path)))));
    }

    // Most games, for anyone or for players who never left their club.
    function games() {
      const body = el('div');
      const show = one => {
        const people = one ? d.one_club_ironwomen : d.most_games, most = d.most_games[0].games;
        body.replaceChildren(list(people.map(p => {
          const clubs = (p.clubs || p.club).split(' → '), fill = el('i');
          fill.style.width = `${100 * p.games / most}%`;
          fill.style.background = teamColor(clubs[clubs.length - 1]);
          return el('li', 'cq-row cq-bar-row', face(p), link(p), path(clubs.join(' → ')), el('span', 'cq-bar', fill), el('b', 'cq-value', String(p.games)));
        })));
      };
      const tabs = el('div', 'fact-tabs', ...[['Any club', false], ['Never left their club', true]].map(([label, one]) => {
        const b = el('button', 'fact-tab', label);
        b.type = 'button';
        b.setAttribute('aria-pressed', String(!one));
        b.addEventListener('click', () => {
          tabs.querySelectorAll('button').forEach(o => o.setAttribute('aria-pressed', String(o === b)));
          show(one);
        });
        return b;
      }));
      show(false);
      return card('Ironwomen', 'Most career games, playoffs included.', tabs, body);
    }

    // One dot for every player; the coloured ones never missed a season.
    function present() {
      const dots = el('div', 'cq-dots');
      dots.setAttribute('role', 'img');
      dots.setAttribute('aria-label', `${d.ever_present.count} of ${d.players} players`);
      for (let i = 0; i < d.players; i++) dots.append(el('i', i < d.ever_present.count ? 'on' : ''));
      const years = d.ever_present.seasons.map(s => s.replace(' Regular Season', '')).join(', ');
      return card('Here from the start', `${d.ever_present.count} of ${d.players} players appeared in all three full regular seasons (${years}). Each dot is a player.`, dots);
    }

    // Gaps between two games, on one shared calendar.
    function layoffs() {
      const rows = d.layoffs.slice(0, 5);
      const start = +at('2024-01-01'), end = Math.max(+at(META.last_game_date), ...rows.map(p => +at(p.to_date))) + 20 * DAY;
      const x = t => `${100 * (t - start) / (end - start)}%`;
      const axis = el('div', 'cq-axis');
      // A year starting at the very edge has no room for its label.
      for (let y = 2024; +at(`${y}-01-01`) < end - 0.08 * (end - start); y++) {
        const mark = el('span', '', String(y));
        mark.style.left = x(+at(`${y}-01-01`));
        axis.append(mark);
      }
      const items = rows.map(p => {
        const gap = el('i'), track = el('span', 'cq-track', gap);
        gap.style.left = x(+at(p.from_date));
        gap.style.right = `calc(100% - ${x(+at(p.to_date))})`;
        track.title = `${fmtDate(p.from_date)} to ${fmtDate(p.to_date)}`;
        const li = el('li', 'cq-row cq-gap-row', face(p), link(p), el('b', 'cq-value', `${nf.format(p.days)} days`), track);
        li.append(el('span', 'visually-hidden', track.title));
        return li;
      });
      return card('The long way back', 'Longest waits between two games. Each line runs from the last game before the gap to the first one after it.', list(items), axis);
    }

    function wonders() {
      const people = list(d.one_game.recent.map(p => portrait(p, club(p.club), ` ${fmtDate(p.date)}`)));
      people.classList.add('cq-faces');
      return card('One-game wonders', `${d.one_game.count} players played exactly one game and haven't dressed since.`, people);
    }

    const cards = [ages(), hoppers(), games(), layoffs(), present(), wonders()];
    if (d.boomerangs_total) cards.push(card('Boomerangs', 'Left a club, then came back to it.',
      list(d.boomerangs.slice(0, 6).map(p => el('li', 'cq-row', face(p), link(p), path(p.path))))));
    mount.replaceChildren(el('div', 'fact-grid', ...cards),
      el('p', 'fact-note', `${d.scope} ${d.players} players. Clubs follow the team on each game-log row, so a mid-season trade counts as a new club.`));
  };
})();
