"""Build per-season, per-team oddities for teams.html.

Output: PWHL/data/json/pwhl_team_oddities.json
Scope: regular seasons only; a player counts for a club if they appeared in a
game log for that club that season (so camp invitees and unsigned draftees are
left out). Ages are as of the season's start date. Hometown distances use
GeoNames city reference points (see build_geonames_lookup.py).
"""

import csv
import json
import re
import statistics
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from origins_places import parse_place
from pwhl_geography import great_circle_km, home_venue_points

DATA = Path(__file__).resolve().parents[1] / "data"
OUT = DATA / "json" / "pwhl_team_oddities.json"
LOCAL_KM = 100


def rows(name):
    with (DATA / name).open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def parse_date(text):
    try:
        y, m, d = (int(x) for x in text.split("-"))
        return date(y, m, d)
    except (ValueError, AttributeError):
        return None


def inches(text):
    m = re.match(r"(\d+)'\s*(\d+)", text or "")
    return int(m.group(1)) * 12 + int(m.group(2)) if m else None


def fmt_height(i):
    return f"{int(i) // 12}'{int(round(i)) % 12}\""


def main():
    seasons = {r["season_id"]: r for r in rows("pwhl_seasons.csv")}
    regular = {sid: s for sid, s in seasons.items() if s["career"] == "1" and s["playoff"] == "0"}
    teams = rows("pwhl_teams.csv")
    code_by_id = {(t["season_id"], t["team_id"]): t["team_code"] for t in teams}
    name_by_code = {}
    for t in teams:
        name_by_code[t["team_code"]] = t["team_city"] or t["team_name"]
    home = home_venue_points(teams, rows("pwhl_game_summaries.csv"), rows("PWHL_Venues.csv"))

    geo = json.loads((DATA / "geonames_hometowns.json").read_text(encoding="utf-8"))["places"]
    info = {}
    for p in rows("pwhl_players_info.csv"):
        place = parse_place(p["birthplace"], p["hometown"], p["nationality"])
        key = "|".join((place["city"], place["region"], place["country"])) if place else None
        info[p["player_id"]] = {"place": place, "geo": geo.get(key)}

    roster = {(r["season_id"], r["player_id"]): r for r in rows("pwhl_team_rosters.csv")}
    played = defaultdict(set)
    for g in rows("pwhl_player_game_logs.csv"):
        sid = g.get("season_id", "")
        if sid in regular and g.get("player_id") and g.get("player_team"):
            played[(sid, g["player_team"])].add(g["player_id"])

    travel = {}
    tpath = DATA / "json" / "pwhl_travel_2025_26.json"
    if tpath.exists():
        travel = json.loads(tpath.read_text(encoding="utf-8"))

    out = {"seasons": {}, "local_km": LOCAL_KM}
    for sid, s in sorted(regular.items(), key=lambda kv: int(kv[0])):
        start = parse_date(s["start_date"])
        club = {}
        for (psid, team_id), pids in played.items():
            if psid != sid or (sid, team_id) not in code_by_id:
                continue
            code = code_by_id[(sid, team_id)]
            ppl = []
            for pid in sorted(pids, key=int):  # fixed order, so ties resolve the same way every run
                r = roster.get((sid, pid))
                if not r:
                    continue
                dob = parse_date(r.get("birthdate", ""))
                ppl.append({
                    "id": pid, "name": r.get("display_name") or r.get("name") or f'{r["first_name"]} {r["last_name"]}',
                    "first": r["first_name"].strip(), "dob": dob, "h": inches(r.get("height", "") or r.get("h", "")),
                    "shoots": r.get("shoots", ""), "pos": r.get("position", ""),
                    "jersey": r.get("tp_jersey_number", ""), **info.get(pid, {"place": None, "geo": None}),
                })
            if len(ppl) < 10:
                continue
            ages = [((start - p["dob"]).days / 365.25, p) for p in ppl if p["dob"] and start]
            hts = [(p["h"], p) for p in ppl if p["h"]]
            skaters = [p for p in ppl if p["pos"] != "G" and p["shoots"] in ("L", "R")]
            arena = (home.get((sid, code)) or {}).get("point")
            dists = [(great_circle_km((p["geo"]["lat"], p["geo"]["lon"]), arena), p)
                     for p in ppl if p["geo"] and arena]
            countries = Counter(p["place"]["country"] for p in ppl if p["place"])
            firsts = Counter(p["first"] for p in ppl if p["first"])
            days = defaultdict(list)
            for p in ppl:
                if p["dob"]:
                    days[(p["dob"].month, p["dob"].day)].append(p["name"])
            nums = [int(p["jersey"]) for p in ppl if str(p["jersey"]).isdigit()]
            rec = {
                "team": name_by_code.get(code, code), "players": len(ppl),
                "avg_age": round(statistics.mean(a for a, _ in ages), 1) if ages else None,
                "oldest": ({"name": max(ages, key=lambda t: t[0])[1]["name"], "age": round(max(ages, key=lambda t: t[0])[0], 1)} if ages else None),
                "youngest": ({"name": min(ages, key=lambda t: t[0])[1]["name"], "age": round(min(ages, key=lambda t: t[0])[0], 1)} if ages else None),
                "avg_height_in": round(statistics.mean(h for h, _ in hts), 1) if hts else None,
                "tallest": ({"name": max(hts, key=lambda t: t[0])[1]["name"], "height": fmt_height(max(hts, key=lambda t: t[0])[0])} if hts else None),
                "shortest": ({"name": min(hts, key=lambda t: t[0])[1]["name"], "height": fmt_height(min(hts, key=lambda t: t[0])[0])} if hts else None),
                "lefty_pct": round(100 * sum(1 for p in skaters if p["shoots"] == "L") / len(skaters)) if skaters else None,
                "measured_home": len(dists),
                "avg_home_km": round(statistics.mean(d for d, _ in dists)) if dists else None,
                "local_players": sum(1 for d, _ in dists if d <= LOCAL_KM),
                "farthest_home": ({"name": max(dists, key=lambda t: t[0])[1]["name"], "km": round(max(dists, key=lambda t: t[0])[0]),
                                   "place": max(dists, key=lambda t: t[0])[1]["place"]["city"]} if dists else None),
                "countries": len(countries),
                "outside_na_pct": round(100 * sum(n for c, n in countries.items() if c not in ("Canada", "United States")) / sum(countries.values())) if countries else None,
                "top_first_name": ({"name": firsts.most_common(1)[0][0], "count": firsts.most_common(1)[0][1]} if firsts and firsts.most_common(1)[0][1] >= 2 else None),
                "shared_birthdays": [{"month": m, "day": d, "players": names} for (m, d), names in sorted(days.items()) if len(names) >= 2],
                "jersey_range": [min(nums), max(nums)] if nums else None,
            }
            if sid == "8" and code in travel.get("teams", {}):
                tt = travel["teams"][code]["totals"]
                rec["travel_km"] = round(tt["km"])
                rec["travel_hours"] = round(tt["hours"])
            club[code] = rec
        if club:
            out["seasons"][sid] = {"label": s["season_name"], "teams": club}

    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {OUT.name}: seasons {', '.join(out['seasons'])}")


if __name__ == "__main__":
    main()
