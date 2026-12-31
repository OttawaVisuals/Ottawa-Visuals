# PWHL Dashboard

**Live:** [`pwhl.html`](pwhl.html) (embedded on the homepage as report *PWHL dashboard*)

Standings, team and player pages, historical season replays and superlatives across
every PWHL season, refreshed daily from the league's own stats feed (HockeyTech).

## Pages

Forecasts are paused; the old forecast URL returns to the historical dashboard.

Every active page shares one header (site bar, PWHL section nav, team-logo strip, "data
through" date) and remembers the season you picked (`?season=` / localStorage).

| Page | What's on it |
|---|---|
| `pwhl.html` | Home: a shareable fact of the day (`?fact=<id>` links to one fact) and a rotating "Did you know?" strip (`home-facts.js`, from the origins, team and career-quirk data), a team picker that recolours the page and shows that roster's oddities (`home-team.js`), six weekly award picks, then current standings, latest results and next games (schedule from `pwhl_elo.json`, without forecasts), player leaders, links to every page, all-time league KPIs, a season-by-season summary and the playoff bracket |
| `teams.html` | Team cards, team oddities (roster age and height, hometown distance, name twins, shared birthdays, travel), goals for/against, special teams and attendance |
| `team.html?code=OTT` | One team: historical record tiles, place in the standings and results against every club, top contributors, home/away team shot maps with a game-by-game timeline, goalie shot maps, player award leaders, most-used lines, roster stats, game log, franchise leaders, current roster |
| `game.html?id=<game_id>` | One game: score by period, its oddest stat, an unofficial player award, a shot-by-shot replay, goals and a side-by-side comparison. Without an id it opens the newest game. Linked from the home results and the team and player game logs |
| `players.html` | Career quirks as pictures (ages, club-hoppers, ironwomen, long layoffs, players here from the start, one-game wonders), player search and sortable tables of every skater and goalie |
| `player.html?id=<player_id>` | One player: role tag, season tiles, game-by-game chart, shot map, goalie matchups, home/away split, best games, career table, game log |
| `superlatives.html` | Tongue-in-cheek player awards (totals or per 60), historical team awards, the Rap Sheet, the Hall of Sustained Quirk |
| `travel.html` | Animated, estimated regular-season itineraries for every team (2026–27 so far, updated daily, and 2025–26), with road, air and airport-drive distances and times |
| `recap.html` | Replay of each regular season, up to 75 seconds long, through playoffs and the champion finale; the season in progress gains a frame per game date (its playoffs wait for a bracket that fits the 2026-27 format), with modeled routes, playoff bracket, game highlights, counters and team trends |
| `origins.html` | Origins and oddities: players per country, province and state (total and per capita), smallest hometowns, same-town teammates, birthday twins, home-to-arena distance, plus the zoomable birthplace map with season selector |
| `movement.html` | Player movement: a team network (one dot per player-team, one directional line per move between clubs) and a map view, with a team filter and period selector |
| `quiz.html`, `quiz.js`, `pwhl-quiz.css` | Daily quiz: five questions, the same for everyone; score and streak are kept on the visitor's device |
| `guide.html`, `guide.js`, `pwhl-guide.css` | New fan guide: games, points, unusual rules and the 2026-27 playoff format, with today's seeds. Rules are written by hand: re-check them against thepwhl.com each fall and update the "Rules checked" date |
| `methodology.html` | Data sources, stat definitions, known coverage limits and league shot patterns |

## Layout

Publication review corrections, their causes and verification are recorded in
[`ACCURACY_FIXES.md`](ACCURACY_FIXES.md).
Mobile layout checks, fixes and device-testing limits are recorded in
[`MOBILE_CHECKS.md`](MOBILE_CHECKS.md).

| Path | Purpose |
|---|---|
| `pwhl.css` | Shared styles for all pages |
| `pwhl-teams.js` | Team colours (`PWHL_TEAM_COLORS`), the in-bar label Chart.js plugin, the "show all rows" helper |
| `team-compare.js`, `team-shots.js` | Team page: standings race and win-loss strips; playback of the shot maps |
| `game-calendar.js` | Home page: start times in the reader's time zone, one-game calendar files and the subscribe buttons |
| `game-page.js`, `pwhl-game.css` | Game page rendering, replay and styles |
| `pwhl-core.js` | Shared header: page links, season control (year plus preseason/regular/playoffs) and team logos, which always open the team page; theme hook, JSON loader (`PWHL.load`), chart helpers, sortable tables |
| `pwhl-sections.js` | Render functions for the dashboard sections; each page calls the ones it shows |
| `scripts/daily_update.R` | Pulls the latest games/standings/players from the PWHL stats feed. Re-reads the last 14 days of games and this season's player profiles on every run, to pick up scoring corrections and moves |
| `scripts/build_dashboard_json.py` | Aggregates the raw CSVs in `data/` into the `data/json/` files the pages read, including one `players/<id>.json` per player, home/away team shot maps, goalie lines, the rap sheet and current rosters |
| `scripts/pwhl_stats.py` | Shared rules for duplicate stat rows, league-wide player totals, club-specific splits and matching shot/goal events |
| `data/json/pwhl_team_players.json` | Season × club × player splits for team pages; league leaderboards and awards use separate combined-player totals |
| `tests/test_stats.py` | Counting regressions, including traded players, shot/goal reconciliation and roster labels; run after the dashboard and team-award builders |
| `scripts/build_origins_map.py` | Daily: the birthplace map on `origins.html`, one entry per regular season with games. Prints any place it cannot locate |
| `scripts/build_calendars.py`, `scripts/pwhl_schedule.py` | Daily: `data/calendars/<team code>.ics` and `all.ics`, which people subscribe to, so keep the file names and event UIDs. Start times are Eastern in the feed and UTC in the files; an unannounced time becomes an all-day event |
| `tests/test_calendars.py` | Start-time reading and calendar file format |
| `scripts/build_quiz.py` | Daily, after the game pages: `pwhl_quiz.json`, with questions ten days ahead. Days up to tomorrow are locked so nobody's quiz changes. To add a question type, write a function and put it in `SLOTS` |
| `tests/test_quiz.py` | Quiz answers rechecked from the raw files, and the locking rule |
| `scripts/build_game_pages.py` | Daily: one `games/<id>.json` per finished game, plus `pwhl_game_teasers.json` for the home page. Oddities and awards are chosen by rarity against all regular-season and playoff games; add one in its `ODD` or `AWARDS` table. Skips games whose goals don't match the score |
| `tests/test_game_pages.py` | Rules behind the game pages: score matching, shot direction, comebacks, rarity counts |
| `scripts/check_data.py` | Last step before the daily commit: every finished game is complete, sources agree, no file suddenly shrank. Any failure skips the publish, so the last good version stays live |
| `tests/test_check_data.py` | Feeds `check_data.py` each kind of bad data and confirms that it stops |
| `scripts/build_pwhl_overview.py` | Builds league-wide completed-game totals for the dashboard home KPIs |
| `scripts/import_pwhl_salary_guide.py` | One-time extraction of the supplied PWHLPA 2025–26 salary PDF into the reviewable salary CSV (requires `pypdf`) |
| `scripts/build_pwhl_team_awards.py` | Builds season-by-season team scoring concentration, penalty-rate and listed-salary distribution comparisons |
| `scripts/build_pwhl_recap.py` | Daily. Reconstructs regular-season standings, playoff bracket snapshots, game highlights, birthplace counts and running counters; validates season-end team totals and writes `pwhl_season_recap.json` |
| `scripts/geocode_recap_birthplaces.py` | One-time, cached lookup of player birthplace coordinates; run manually when new birthplace names are added, then rebuild the recap JSON |
| `scripts/build_elo.py` | Team Elo ratings, upcoming-game win chances and 10,000-run playoff simulations; writes `pwhl_elo.json`. The playoff format per league year lives in its `FORMATS` dict, so update it when the league changes format |
| `scripts/build_models.py` | Builds optional experimental model artifacts and most-used 5v5 line summaries; active pages do not use the experimental outputs |
| `data/*.csv` | Raw pulled data (games, players, standings, rosters, play-by-play, transactions, venues, logos, media) |
| `data/pwhl_salaries_2025_26.csv` | Player/team salary rows extracted from the PWHLPA salary guide; 2025–26 only |
| `data/json/` | Committed build output for the pages, including `pwhl_meta.json` |

When `pwhl-core.js` changes, bump its `?v=` value on every PWHL HTML page.
GitHub Pages caches JavaScript, and an unchanged URL can keep the old navigation
visible after a deployment.

## Season links and player search

Season selections are written to `?season=` as well as localStorage. Player and
team links carry that season; the player header labels selected-season teams
separately from the latest roster. The players directory also preserves name
filter (`q`), team (`team`), position (`pos`), and goalie view (`kind=goalies`) in
its URL. Search ignores accents and common apostrophe/hyphen differences and
shows selectable matches instead of choosing the first partial match.
Goalie comparisons also save `min_gp`: the default is five games, adjustable
from zero (all goalies) to 100. This is a reader-controlled small-sample filter,
not an official league qualification. The page states the applied threshold
and exclusions. Tapping or clicking a shooting-scatter point shows its stats
and a profile link for the selected season; filtering removes stale selections.

Shared sortable tables use native buttons with `aria-sort`, retain keyboard
focus after sorting, and announce direction changes. Page load failures offer
a plain-language message and a retry button; technical details stay in the
console.

## Award icons

The award SVGs in `icon-concepts/` share a 96 × 64 canvas and use theme-aware
outlines, orange accents and simplified shapes for the 62 × 40 card and 28 × 24
Hall displays. Edit the individual SVGs, then run
`python PWHL/scripts/build_award_sprite.py` to refresh `icon-concepts/awards.svg`.
The dashboard uses that sprite so colours follow the selected page theme;
standalone SVGs follow the operating system theme. After editing icons, bump the
sprite version in `awardIcon()` and the `pwhl-sections.js?v=` value on its HTML
consumers. Point Producer, its rate variant, and Fair Pay use distinct icons.

## Team travel estimates

On narrow screens the map centres on the current route marker. Manual panning
pauses following; the Follow route button, a new team, or selecting another leg
recentres it. A swipe/keyboard hint appears when the map is wider than its panel.

`python PWHL/scripts/build_pwhl_travel.py` rebuilds one travel JSON per
season in its `SEASONS` list, from game summaries and venue coordinates. The daily job runs it.
A season in progress stops at each team's latest game. A rink without coordinates or a mapped
airport stops the build with its name and keeps the saved files. To add a season, extend
`SEASONS` and `TRAVEL_FILES` in `pwhl-travel.js`. Airport positions are a selected
snapshot from OurAirports in `data/pwhl_travel_airports.csv`. On first build the
script queries OSRM for road distance/time and saves responses in
`data/pwhl_travel_road_cache.json`; later builds work from that cache.

Each team starts from its most-used home rink. The model assumes a return there
when there are more than four days between games while outside its home market.
A leg is assigned bus if its OSRM road route is at
most 400 miles, otherwise air between the listed major airports plus road
transfers. The map is schematic, and neither mode nor itinerary is a record of
what the team actually booked. The league CBA also uses a six-hour rule, which
this simplified distance-only scenario does not apply.

## Rebuilding the data

```r
Rscript PWHL/scripts/daily_update.R
```
```bash
python PWHL/scripts/build_dashboard_json.py
```
```bash
python PWHL/scripts/build_calendars.py
```
```bash
python PWHL/scripts/build_game_pages.py
```
```bash
python PWHL/scripts/build_quiz.py
```
```bash
python PWHL/scripts/build_pwhl_overview.py
```
```bash
python PWHL/scripts/build_pwhl_team_awards.py
```
```bash
python PWHL/scripts/build_pwhl_recap.py
```
```bash
python PWHL/scripts/build_models.py
```
```bash
python PWHL/scripts/build_elo.py
```

Run them in that order from the repo root: the model step reads the meta/awards JSON
the aggregator writes, and needs `data/pwhl_pbp.csv` (gitignored, cached in CI).
