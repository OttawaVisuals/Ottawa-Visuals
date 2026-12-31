"""Build the calendars people can subscribe to from the home page.

Run from the repo root:
  python PWHL/scripts/build_calendars.py

Output: PWHL/data/calendars/<team code>.ics and all.ics (every club), for the
current regular season and its playoffs. Finished games stay so they don't
vanish from someone's calendar, without scores so nothing is spoiled. A game
keeps its UID, so a changed start time moves the event instead of adding one.
"""

import csv
import re
from datetime import date, timedelta
from pathlib import Path

from pwhl_schedule import arena, start_time

DATA = Path(__file__).resolve().parents[1] / "data"
SITE = "https://ottawavisuals.github.io/Ottawa-Visuals/PWHL/"
LENGTH = timedelta(hours=2, minutes=30)


def rows(data, name):
    with (data / name).open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def text(value):
    return re.sub(r"([\\;,])", r"\\\1", value).replace("\n", "\\n")


def fold(line):
    """Calendar lines may be 75 bytes long; the rest continues after a space."""
    out, size = "", 0
    for ch in line:
        n = len(ch.encode("utf-8"))
        if size + n > 75:
            out += "\r\n "
            size = 1
        out += ch
        size += n
    return out


def event(game, teams, stamp):
    away, home = (teams[(game["season_id"], game[k])] for k in ("visiting_team_id", "home_team_id"))
    uid = f"pwhl-{game['game_id']}@ottawavisuals.github.io"
    day = date.fromisoformat(game["date_played"])
    start, done = start_time(game), game["is_final"] == "TRUE"
    title = f"{away['team_city']} at {home['team_city']} (PWHL)"
    note = "Unofficial calendar by Ottawa Visuals. Start times can change."
    if start:
        when = [f"DTSTART:{start:%Y%m%dT%H%M%SZ}", f"DTEND:{start + LENGTH:%Y%m%dT%H%M%SZ}"]
    else:
        when = [f"DTSTART;VALUE=DATE:{day:%Y%m%d}", f"DTEND;VALUE=DATE:{day + timedelta(1):%Y%m%d}"]
        if not done:
            title += ", time to be announced"
    lines = ["BEGIN:VEVENT", f"UID:{uid}", f"DTSTAMP:{stamp}", *when, f"SUMMARY:{text(title)}"]
    if arena(game):
        lines.append(f"LOCATION:{text(arena(game))}")
    url = SITE + (f"game.html?id={game['game_id']}" if done else "pwhl.html")
    return [*lines, f"DESCRIPTION:{text(note)}", f"URL:{url}", "TRANSP:TRANSPARENT", "END:VEVENT"]


def calendar(name, games, teams, stamp):
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Ottawa Visuals//PWHL schedule//EN", "CALSCALE:GREGORIAN",
             "METHOD:PUBLISH", f"X-WR-CALNAME:{text(name)}", "REFRESH-INTERVAL;VALUE=DURATION:PT12H", "X-PUBLISHED-TTL:PT12H"]
    for g in games:
        lines += event(g, teams, stamp)
    return "\r\n".join(map(fold, [*lines, "END:VCALENDAR"])) + "\r\n"


def main(data=DATA):
    out = data / "calendars"
    seasons = rows(data, "pwhl_seasons.csv")
    teams = {(t["season_id"], t["team_id"]): t for t in rows(data, "pwhl_teams.csv") if t["team_code"] not in ("", "NA", "TBD")}
    regular = max((s for s in seasons if s["career"] == "1" and s["playoff"] != "1"), key=lambda s: s["start_date"])
    wanted = {regular["season_id"]} | {s["season_id"] for s in seasons if s["playoff"] == "1" and s["start_date"] > regular["start_date"]}
    games = [g for g in rows(data, "pwhl_season_game_ids.csv") if g["season_id"] in wanted
             and all((g["season_id"], g[k]) in teams for k in ("home_team_id", "visiting_team_id"))]
    games.sort(key=lambda g: (g["date_played"], int(g["game_id"])))
    # A fixed stamp keeps the files unchanged on days when no game moved.
    stamp = regular["start_date"].replace("-", "") + "T000000Z"

    out.mkdir(exist_ok=True)
    clubs = {t["team_code"]: t for (sid, _), t in teams.items() if sid == regular["season_id"]}
    for code, club in clubs.items():
        mine = [g for g in games if code in (teams[(g["season_id"], g["home_team_id"])]["team_code"],
                                             teams[(g["season_id"], g["visiting_team_id"])]["team_code"])]
        (out / f"{code}.ics").write_text(calendar(f"{club['team_name']} games", mine, teams, stamp), encoding="utf-8", newline="")
    (out / "all.ics").write_text(calendar("PWHL games", games, teams, stamp), encoding="utf-8", newline="")
    print(f"  {len(clubs) + 1} calendars, {len(games)} games, {sum(start_time(g) is None for g in games)} without a start time")


if __name__ == "__main__":
    main()
