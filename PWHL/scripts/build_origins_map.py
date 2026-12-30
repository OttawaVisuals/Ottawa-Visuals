"""Build the birthplace map behind origins.html, for every regular season.

Runs in the daily update, so a new season appears once its first games are in.
Input (all committed): pwhl_seasons.csv, pwhl_player_game_logs.csv,
pwhl_players_info.csv, pwhl_birthplace_coordinates.json (OpenStreetMap) and
geonames_hometowns.json (GeoNames, fills the places the first one lacks).
Output: PWHL/data/json/pwhl_origins_map.json

A player's place is their birthplace, or hometown when that is blank, as in
build_origins_facts.py. Places in neither list are counted but not mapped; add
them by rerunning build_geonames_lookup.py by hand.
"""

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from origins_places import fold, parse_place

DATA = Path(__file__).resolve().parents[1] / "data"
OUT = DATA / "json" / "pwhl_origins_map.json"


def rows(name):
    with (DATA / name).open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def place_key(place):
    """Same key for "Toronto, ON, Canada" and "Toronto, Ontario, Canada"."""
    return "|".join(fold(place[k]) for k in ("city", "region", "country"))


def place_label(place):
    return ", ".join(x for x in (place["city"], place["region"], place["country"]) if x)


def coordinate_lookup(osm, geonames):
    """{place key: [lon, lat]}. OpenStreetMap wins, unless it matched a whole
    county ("Madison County" for Madison, Ohio) and GeoNames has the town."""
    points = {}
    for key, v in geonames.items():
        city, region, country = key.split("|")
        points[place_key({"city": city, "region": region, "country": country})] = [v["lon"], v["lat"]]
    for name, v in osm.items():
        place = parse_place(name, "") if v else None
        if place and not (v.get("label", "").endswith(" County") and place_key(place) in points):
            points[place_key(place)] = [v["lon"], v["lat"]]
    return points


def season_map(player_ids, info, points):
    counts, labels, unplaced = Counter(), {}, 0
    for pid in sorted(player_ids, key=int):
        p = info.get(pid) or {}
        place = parse_place(p.get("birthplace"), p.get("hometown"), p.get("nationality"))
        if not place:
            unplaced += 1
            continue
        key = place_key(place)
        counts[key] += 1
        labels.setdefault(key, place_label(place))
    places = [{"name": labels[k], "count": n, "coordinates": points.get(k)} for k, n in counts.items()]
    return {"players": len(player_ids), "unknown": unplaced, "places": sorted(places, key=lambda x: x["name"])}


def main():
    info = {p["player_id"]: p for p in rows("pwhl_players_info.csv")}
    played = defaultdict(set)
    for r in rows("pwhl_player_game_logs.csv"):
        played[r["season_id"]].add(r["player_id"])
    osm = json.loads((DATA / "json" / "pwhl_birthplace_coordinates.json").read_text(encoding="utf-8"))["locations"]
    geonames = json.loads((DATA / "geonames_hometowns.json").read_text(encoding="utf-8"))["places"]
    points = coordinate_lookup(osm, geonames)

    seasons = {}
    for s in rows("pwhl_seasons.csv"):
        sid = s["season_id"]
        if s["career"] == "1" and s["playoff"] == "0" and played[sid]:
            label = s["season_name"].replace(" Regular Season", "").replace("-", "\u2013")
            seasons[sid] = {"label": label, **season_map(played[sid], info, points)}
    OUT.write_text(json.dumps({"seasons": seasons}, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    for sid, s in seasons.items():
        missing = [p["name"] for p in s["places"] if not p["coordinates"]]
        mapped = sum(p["count"] for p in s["places"] if p["coordinates"])
        print(f"season {sid}: {mapped}/{s['players']} players mapped, no birthplace {s['unknown']}, not located {missing}")


if __name__ == "__main__":
    main()
