"""Build the odd-facts JSON behind origins.html (story cards).

Inputs (all committed): pwhl_players_info.csv, geonames_hometowns.json (from
build_geonames_lookup.py), region_populations.csv, team/venue/game/roster CSVs.
Output: PWHL/data/json/pwhl_origins_facts.json

Scope: every player in the stats feed, all seasons. A player's place is their
birthplace, or hometown when the birthplace is 'NA'. Their club comes from the
latest roster, because the club saved in pwhl_players_info.csv goes out of date.
"""

import csv
import json
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from origins_places import parse_place
from pwhl_geography import great_circle_km, home_venue_points
from pwhl_stats import latest_clubs

DATA = Path(__file__).resolve().parents[1] / "data"
OUT = DATA / "json" / "pwhl_origins_facts.json"
MIN_PER_CAPITA_PLAYERS = 2


def rows(name):
    with (DATA / name).open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def per_million(count, population):
    return round(count / population * 1_000_000, 2) if population else None


def parse_dob(text):
    try:
        y, m, d = (int(x) for x in text.split("-"))
        return date(y, m, d)
    except (ValueError, AttributeError):
        return None


def main():
    players = rows("pwhl_players_info.csv")
    geo = json.loads((DATA / "geonames_hometowns.json").read_text(encoding="utf-8"))
    country_pop = geo["country_population"]
    region_pop = {(r["region"], r["country"]): int(r["population"]) for r in rows("region_populations.csv")}

    teams = rows("pwhl_teams.csv")
    home = home_venue_points(teams, rows("pwhl_game_summaries.csv"), rows("PWHL_Venues.csv"))
    latest_home = {}
    for (sid, code), v in sorted(home.items(), key=lambda kv: int(kv[0][0]) if kv[0][0].isdigit() else -1):
        latest_home[code] = v

    clubs = latest_clubs(rows("pwhl_seasons.csv"), teams, rows("pwhl_team_rosters.csv"),
                         rows("pwhl_player_game_logs.csv"))

    people = []
    for p in players:
        place = parse_place(p["birthplace"], p["hometown"], p["nationality"])
        person = {"id": p["player_id"], "name": p["player_name"], "team": clubs.get(p["player_id"], p["most_recent_team_code"]),
                  "dob": parse_dob(p["date_of_birth"]), "place": place}
        if place:
            key = "|".join((place["city"], place["region"], place["country"]))
            person["key"] = key
            person["geo"] = geo["places"].get(key)
            person["label"] = ", ".join(x for x in (place["city"], place["region"] or place["country"]) if x)
            if place["region"]:
                person["label"] = f'{place["city"]}, {place["region"]}' + (
                    "" if place["country"] in ("Canada", "United States") else f', {place["country"]}')
        people.append(person)
    placed = [x for x in people if x["place"]]

    def ref(x):
        return {"id": x["id"], "name": x["name"], "team": x["team"]}

    # 1. Countries and regions: totals and per capita.
    by_country = Counter(x["place"]["country"] for x in placed)
    countries = [{"country": c, "players": n, "per_million": per_million(n, country_pop.get(c))}
                 for c, n in by_country.most_common()]
    by_region = Counter((x["place"]["region"], x["place"]["country"]) for x in placed
                        if x["place"]["region"] and x["place"]["country"] in ("Canada", "United States"))
    regions = [{"region": r, "country": c, "players": n, "population": region_pop.get((r, c)),
                "per_million": per_million(n, region_pop.get((r, c)))}
               for (r, c), n in by_region.most_common()]

    # 2. Smallest hometowns (only places GeoNames could size).
    by_place = defaultdict(list)
    for x in placed:
        by_place[x["key"]].append(x)
    sized = [(xs[0]["geo"]["population"], xs[0]["label"], xs) for xs in by_place.values() if xs[0]["geo"]]
    smallest = [{"place": label, "population": pop, "players": [ref(x) for x in xs]}
                for pop, label, xs in sorted(sized, key=lambda t: (t[0], t[1]))[:10]]

    # 3. Same-town groups.
    same_town = [{"place": xs[0]["label"], "count": len(xs), "players": [ref(x) for x in xs],
                  "population": (xs[0]["geo"] or {}).get("population")}
                 for xs in by_place.values() if len(xs) >= 2]
    same_town.sort(key=lambda g: (-g["count"], g["population"] or 10**9, g["place"]))

    # 4. Birthdays.
    dated = [x for x in people if x["dob"]]
    by_full = defaultdict(list)
    by_day = defaultdict(list)
    for x in dated:
        by_full[x["dob"]].append(x)
        by_day[(x["dob"].month, x["dob"].day)].append(x)
    exact = [{"date": d.isoformat(), "players": [ref(x) for x in xs]} for d, xs in sorted(by_full.items()) if len(xs) >= 2]
    shared_days = sorted(by_day.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:5]
    shared = [{"month": m, "day": d, "count": len(xs), "players": [ref(x) for x in xs]} for (m, d), xs in shared_days]
    ordered = sorted(dated, key=lambda x: x["dob"])
    oldest = [dict(ref(x), dob=x["dob"].isoformat()) for x in ordered[:3]]
    youngest = [dict(ref(x), dob=x["dob"].isoformat()) for x in ordered[-3:][::-1]]
    leap = [ref(x) for x in dated if x["dob"].month == 2 and x["dob"].day == 29]

    # 5. Home-to-arena distance for each player's most recent club.
    dist = []
    for x in placed:
        g, v = x["geo"], latest_home.get(x["team"])
        if g and v:
            dist.append((round(great_circle_km((g["lat"], g["lon"]), v["point"])), x, v["venue"]))
    dist.sort(key=lambda t: t[0])

    def dist_row(t):
        return dict(ref(t[1]), km=t[0], place=t[1]["label"], arena=t[2].split("|")[0].strip())

    far_pool = [t for t in dist if t[0] > 0]
    result = {
        "scope": "Every player in the PWHL stats feed, all seasons. Place = birthplace, or hometown where birthplace is blank.",
        "players_total": len(people),
        "players_with_place": len(placed),
        "countries": countries,
        "regions": regions,
        "per_capita_min_players": MIN_PER_CAPITA_PLAYERS,
        "smallest_hometowns": smallest,
        "hometowns_sized": len(sized),
        "hometowns_unsized": sum(1 for xs in by_place.values() if not xs[0]["geo"]),
        "same_town": same_town[:12],
        "birthdays": {"exact_twins": exact, "most_shared_days": shared, "oldest": oldest,
                      "youngest": youngest, "leap_day": leap, "players_with_dob": len(dated)},
        "distance": {"closest": [dist_row(t) for t in dist[:5]],
                     "farthest": [dist_row(t) for t in far_pool[-5:][::-1]],
                     "players_measured": len(dist)},
        "attribution": geo["source"] + "; region populations: 2021 Canadian and 2020 US censuses.",
    }
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {OUT.name}: {len(placed)}/{len(people)} placed, {len(sized)} towns sized, {len(dist)} distances")


if __name__ == "__main__":
    main()
