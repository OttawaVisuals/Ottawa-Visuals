// Daily quiz. The questions come from scripts/build_quiz.py; this page only
// picks today's, keeps score on this device and shares the result.
(function () {
  const byId = id => document.getElementById(id);
  const card = byId('quiz-card'), dots = byId('quiz-dots');
  const KEY = 'pwhl-quiz', EACH = 3;
  const local = ['localhost', '127.0.0.1'].includes(location.hostname);
  const iso = d => d.toLocaleDateString('en-CA');
  const today = (local && new URLSearchParams(location.search).get('day')) || iso(new Date());
  const RANKS = [
    [15, 'Walter Cup champion', 'Perfect. Go tell someone.'],
    [12, 'First-line star', 'You clearly watch the games.'],
    [8, 'Solid second liner', 'Reliable. Coach likes you.'],
    [4, 'Healthy scratch', 'Great view from the press box.'],
    [0, 'Zamboni driver', 'Honestly, the best job in the building.'],
  ];
  let day, quiz, saved, clues = 1;

  // saved = { day, marks: [{ pick, points }], streak, last }
  function read() {
    try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { return {}; }
  }
  function keep() {
    try { localStorage.setItem(KEY, JSON.stringify(saved)); } catch (e) {}
  }
  const dayBefore = d => { const x = new Date(d + 'T12:00:00'); x.setDate(x.getDate() - 1); return iso(x); };
  const nice = d => new Date(d + 'T12:00:00').toLocaleDateString('en-CA', { weekday: 'long', month: 'long', day: 'numeric' });
  const level = p => p === EACH ? 'full' : p ? 'part' : 'miss';
  const points = n => `${n} point${n === 1 ? '' : 's'}`;
  const total = () => saved.marks.reduce((sum, m) => sum + m.points, 0);

  function drawDots() {
    dots.hidden = false;
    dots.innerHTML = quiz.map((q, i) => {
      const m = saved.marks[i];
      return `<li class="${m ? level(m.points) : i === saved.marks.length ? 'now' : ''}"><span class="visually-hidden">Question ${i + 1}: ${m ? points(m.points) : 'not answered'}</span></li>`;
    }).join('');
  }
  function focusTitle() {
    const h = card.querySelector('h2');
    if (h) h.focus({ preventScroll: true });
    if (card.getBoundingClientRect().top < 0) card.scrollIntoView({ block: 'start' });
  }

  function drawQuestion(at, move) {
    const q = quiz[at], mark = saved.marks[at];
    const worth = q.clues ? EACH + 1 - clues : EACH;
    card.hidden = false;
    card.innerHTML = `
      <div class="quiz-kicker">${esc(q.kicker)}<span>${at + 1} of ${quiz.length}${mark ? '' : `, worth ${points(worth)}`}</span></div>
      <h2 tabindex="-1">${esc(q.text)}</h2>
      ${q.clues ? `<ol class="quiz-clues" aria-live="polite">${q.clues.slice(0, mark ? 3 : clues).map(c => `<li>${esc(c)}</li>`).join('')}</ol>` : ''}
      <div class="quiz-options">${q.options.map((o, i) => {
        const right = mark && i === q.answer, wrong = mark && i === mark.pick && !right;
        return `<button type="button" data-pick="${i}"${mark ? ' disabled' : ''} class="${right ? 'right' : wrong ? 'wrong' : ''}">${esc(o)}${right ? '<small>✓ Right answer</small>' : wrong ? '<small>✗ Your pick</small>' : ''}</button>`;
      }).join('')}</div>
      ${q.clues && !mark && clues < q.clues.length ? `<button type="button" class="quiz-btn quiz-more" id="quiz-clue">Another clue (costs 1 point)</button>` : ''}
      ${mark ? `<div class="quiz-why" role="status">${q.photo ? PWHL.image(q.photo) : ''}<div><b>${mark.points ? `Yes! ${points(mark.points)}.` : 'Not this time.'}</b><p>${esc(q.why)}</p></div></div>
      <div class="quiz-actions"><button type="button" class="quiz-btn main" id="quiz-next">${at + 1 < quiz.length ? 'Next question' : 'See my score'}</button><a href="${esc(q.link.href)}" target="_blank" rel="noopener">${esc(q.link.text)}</a></div>` : ''}`;
    drawDots();
    if (move) focusTitle();
  }

  function drawScore(move) {
    const score = total(), out = quiz.length * EACH;
    const [, rank, joke] = RANKS.find(([least]) => score >= least);
    card.hidden = false;
    card.innerHTML = `
      <div class="quiz-kicker">Your score<span>${esc(nice(day))}</span></div>
      <h2 tabindex="-1" class="visually-hidden">You scored ${score} out of ${out}</h2>
      <div class="quiz-score" aria-hidden="true">${score}<small> / ${out}</small></div>
      <p class="quiz-rank">${rank}</p><p>${joke}${saved.streak > 1 ? ` That's ${saved.streak} days in a row.` : ''}</p>
      <div class="quiz-actions"><button type="button" class="quiz-btn main" id="quiz-share">Share my score</button><a href="pwhl.html">Back to the PWHL page</a></div>
      <p class="quiz-status" id="quiz-status" role="status"></p>
      <ol class="quiz-recap">${quiz.map((q, i) => `<li>${saved.marks[i].points ? '✓' : '✗'} ${esc(q.clues ? q.kicker : q.text)} <b>${esc(q.options[q.answer])}.</b> <a href="${esc(q.link.href)}">${esc(q.link.text)}</a></li>`).join('')}</ol>`;
    drawDots();
    if (move) focusTitle();
  }

  // No answers in the shared text, so friends can still play.
  function shareText() {
    const squares = saved.marks.map(m => ({ full: '🟩', part: '🟨', miss: '🟥' })[level(m.points)]).join('');
    const date = new Date(day + 'T12:00:00').toLocaleDateString('en-CA', { month: 'long', day: 'numeric' });
    return `PWHL daily quiz, ${date}: ${total()}/${quiz.length * EACH}\n${squares}`;
  }
  async function share() {
    const url = local ? 'https://ottawavisuals.github.io/Ottawa-Visuals/PWHL/quiz.html' : location.origin + location.pathname;
    const text = shareText(), status = byId('quiz-status');
    if (navigator.share && matchMedia('(pointer: coarse)').matches) {
      try { await navigator.share({ text, url }); return; } catch (err) { if (err.name === 'AbortError') return; }
    }
    try { await navigator.clipboard.writeText(`${text}\n${url}`); status.textContent = 'Copied. Paste it anywhere.'; }
    catch (err) { status.textContent = `Copy this: ${text} ${url}`; }
  }

  card.addEventListener('click', event => {
    const button = event.target.closest('button');
    if (!button || button.disabled) return;
    const at = saved.marks.length;
    if (button.dataset.pick !== undefined) {
      const q = quiz[at], pick = Number(button.dataset.pick);
      saved.marks.push({ pick, points: pick === q.answer ? (q.clues ? EACH + 1 - clues : EACH) : 0 });
      if (saved.marks.length === quiz.length) {
        saved.streak = saved.last === dayBefore(day) ? (saved.streak || 0) + 1 : 1;
        saved.last = day;
      }
      keep();
      drawQuestion(at);
      byId('quiz-next').focus({ preventScroll: true });
    } else if (button.id === 'quiz-clue') {
      clues += 1;
      saved.clues = clues;   // so a reload doesn't win the points back
      keep();
      drawQuestion(at);
      (byId('quiz-clue') || card.querySelector('[data-pick]')).focus();
    } else if (button.id === 'quiz-next') {
      if (at < quiz.length) drawQuestion(at, true); else drawScore(true);
    } else if (button.id === 'quiz-share') share();
  });

  PWHL.load(['meta', 'quiz']).then(() => {
    PWHL.fillHeader();
    const days = Object.keys(QUIZ.days).sort();
    // If the daily update has been down for long, the newest quiz is better than none.
    day = days.filter(d => d <= today).pop() || days[0];
    quiz = QUIZ.days[day];
    byId('quiz-day').textContent = day === today ? `${nice(day)}. Everyone gets the same five. New ones arrive at midnight.`
      : `Today's quiz isn't ready yet, so here is the one for ${nice(day)}.`;
    saved = read();
    if (saved.day !== day || !Array.isArray(saved.marks)) saved = { day, marks: [], streak: saved.streak || 0, last: saved.last };
    clues = saved.clues || 1;
    if (saved.marks.length < quiz.length) drawQuestion(saved.marks.length); else drawScore();
  }).catch(PWHL.fail);
})();
