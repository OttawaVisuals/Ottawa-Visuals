// "Next games" extras on the home page: start times in the reader's own time
// zone, one-game calendar files, and the team calendars to subscribe to.
// The .ics files come from scripts/build_calendars.py.
(function () {
  const FILES = 'data/calendars/';
  const LENGTH = 3 * 60 * 60 * 1000;  // by then a score is overdue, not the game
  const icon = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4M12 13v5M9.5 15.5h5"/></svg>';
  const start = g => g.start ? new Date(g.start) : null;

  const api = window.gameCalendar = {
    over: g => !!g.start && Date.now() > start(g).getTime() + LENGTH,
    // "2026-12-31" in the reader's time zone; the league's date if the time is unknown.
    date: g => g.start ? start(g).toLocaleDateString('en-CA') : g.date,
    today: g => new Date().toLocaleDateString('en-CA', g.start ? {} : { timeZone: 'America/Toronto' }),
    time: g => g.start ? start(g).toLocaleTimeString('en-CA', { hour: 'numeric', minute: '2-digit', timeZoneName: 'short' }) : 'Time to be announced',
    details: (g, label) => `<span class="game-when"><b>${esc(api.time(g))}</b>${g.arena ? `<span>${esc(g.arena)}</span>` : ''}
      <button type="button" class="game-cal" data-calendar-game="${esc(g.game_id)}" title="Add to calendar" aria-label="Add ${esc(label)} to your calendar">${icon}</button></span>`,
  };

  function download(name, content) {
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([content], { type: 'text/calendar;charset=utf-8' }));
    link.download = name;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 10000);
  }
  // Cuts one event out of the full calendar, so both always say the same thing.
  async function addGame(id) {
    const response = await fetch(`${FILES}all.ics`);
    if (!response.ok) throw new Error('calendar: HTTP ' + response.status);
    const all = await response.text();
    const event = all.split('BEGIN:VEVENT').slice(1).find(e => e.includes(`UID:pwhl-${id}@`));
    if (!event) throw new Error('No calendar entry for game ' + id);
    const head = all.slice(0, all.indexOf('BEGIN:VEVENT')).replace(/^(X-WR-CALNAME|REFRESH-INTERVAL|X-PUBLISHED-TTL).*\r\n/gm, '');
    download(`pwhl-game-${id}.ics`, `${head}BEGIN:VEVENT${event.slice(0, event.indexOf('END:VEVENT'))}END:VEVENT\r\nEND:VCALENDAR\r\n`);
  }

  // Draws the subscribe row. Starts on the reader's picked team.
  api.subscribe = function (box, teams) {
    const list = teams.slice().sort((a, b) => a.city.localeCompare(b.city));
    box.innerHTML = `<label for="cal-team">Every game in your calendar</label>
      <div class="cal-row"><select class="ov-select" id="cal-team"><option value="all">All teams</option>${list.map(t => `<option value="${esc(t.code)}">${esc(t.name)}</option>`).join('')}</select>
      <a class="tab-btn" id="cal-apple">Apple or Outlook</a><a class="tab-btn" id="cal-google" target="_blank" rel="noopener">Google</a><a class="tab-btn" id="cal-file" download>File</a></div>
      <p class="note">Apple, Outlook and Google keep updating when a time changes. The file is a one-time copy.</p>
      <p class="note" id="cal-status" role="status"></p>`;
    const select = box.querySelector('select');
    const point = () => {
      const file = new URL(`${FILES}${encodeURIComponent(select.value)}.ics`, location.href);
      const live = file.href.replace(/^https?:/, 'webcal:');
      box.querySelector('#cal-apple').href = live;
      box.querySelector('#cal-google').href = 'https://calendar.google.com/calendar/r?cid=' + encodeURIComponent(live);
      box.querySelector('#cal-file').href = file.href;
      box.querySelector('#cal-file').download = `pwhl-${select.value.toLowerCase()}.ics`;
    };
    api.pickTeam = () => { select.value = list.some(t => t.code === PWHL.favTeam) ? PWHL.favTeam : 'all'; point(); };
    select.addEventListener('change', point);
    api.pickTeam();
  };

  document.addEventListener('click', event => {
    const button = event.target.closest('[data-calendar-game]');
    if (!button) return;
    const status = document.getElementById('cal-status');
    addGame(button.dataset.calendarGame)
      .then(() => { status.textContent = 'Calendar file downloaded. Open it to add the game.'; })
      .catch(err => { console.error(err); status.textContent = "Couldn't make the calendar file. Try again in a moment."; });
  });
})();
