"""One-off: boil the GeoNames dump down to a small lookup for PWHL hometowns.

Usage:
    python PWHL/scripts/build_geonames_lookup.py <dir with cities500.txt,
        admin1CodesASCII.txt, countryInfo.txt>

Writes PWHL/data/geonames_hometowns.json (a few KB). The big dump is never
committed. Re-run only when new players with unseen hometowns appear; the daily
build_origins_facts.py reads the committed JSON and reports unmatched places.
GeoNames data is CC-BY 4.0 (https://www.geonames.org).
"""

import csv
import json
import sys
from pathlib import Path

from origins_places import fold, parse_place

DATA = Path(__file__).resolve().parents[1] / "data"


def main(dump_dir):
    dump = Path(dump_dir)
    admin1 = {}
    for line in (dump / "admin1CodesASCII.txt").read_text(encoding="utf-8").splitlines():
        code, name, *_ = line.split("\t")
        admin1[code] = name

    countries = {}
    for line in (dump / "countryInfo.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("#") or not line.strip():
            continue
        f = line.split("\t")
        countries[f[4]] = {"iso": f[0], "population": int(f[7] or 0)}

    with (DATA / "pwhl_players_info.csv").open(encoding="utf-8", newline="") as fh:
        players = list(csv.DictReader(fh))
    wanted = {}
    for p in players:
        place = parse_place(p["birthplace"], p["hometown"], p["nationality"])
        if place and place["country"] in countries:
            iso = countries[place["country"]]["iso"]
            wanted.setdefault((iso, fold(place["city"])), []).append(place)

    best = {}
    with (dump / "cities500.txt").open(encoding="utf-8", newline="") as fh:
        for row in csv.reader(fh, delimiter="\t", quoting=csv.QUOTE_NONE):
            iso = row[8]
            for name in (row[1], row[2]):
                key = (iso, fold(name))
                if key not in wanted:
                    continue
                region = admin1.get(f"{iso}.{row[10]}", "")
                pop = int(row[14] or 0)
                for place in wanted[key]:
                    if place["region"] and fold(place["region"]) != fold(region):
                        continue
                    k = (place["city"], place["region"], place["country"])
                    if k not in best or pop > best[k]["population"]:
                        best[k] = {"population": pop, "lat": float(row[4]), "lon": float(row[5]),
                                   "geonames": row[1], "admin1": region}

    places = {}
    unmatched = []
    seen = set()
    for p in players:
        place = parse_place(p["birthplace"], p["hometown"], p["nationality"])
        if not place:
            continue
        k = (place["city"], place["region"], place["country"])
        if k in seen:
            continue
        seen.add(k)
        if k in best:
            places["|".join(k)] = best[k]
        else:
            unmatched.append("|".join(k))

    used = {k.split("|")[2] for k in places} | {k.split("|")[2] for k in unmatched}
    out = {
        "source": "GeoNames cities500 + countryInfo (CC-BY 4.0, geonames.org)",
        "country_population": {n: v["population"] for n, v in countries.items() if n in used},
        "places": dict(sorted(places.items())),
        "unmatched": sorted(unmatched),
    }
    (DATA / "geonames_hometowns.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(places)} matched, {len(unmatched)} unmatched")
    for u in unmatched:
        print("  unmatched:", u)


if __name__ == "__main__":
    main(sys.argv[1])
