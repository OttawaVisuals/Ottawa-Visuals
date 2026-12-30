"""Fetch monthly all-items CPI for Canada from Statistics Canada. Stdlib only.

Writes Mortgage/Static/cpi.json; build_json.py turns it into JSON/cpi.json.
Run weekly by .github/workflows/refresh.yml. On any problem the saved file is kept.
"""
import json
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "Static" / "cpi.json"
API = "https://www150.statcan.gc.ca/t1/wds/rest/getDataFromCubePidCoordAndLatestNPeriods"
TABLE, COORD = 18100004, "2.2.0.0.0.0.0.0.0.0"  # Canada, all-items, 2002=100
START = "2005-01"  # first month of the benchmark price history


def main():
    query = json.dumps([{"productId": TABLE, "coordinate": COORD, "latestN": 600}]).encode()
    request = urllib.request.Request(API, data=query, headers={"Content-Type": "application/json", "User-Agent": "cpi-refresh/1.0"})
    with urllib.request.urlopen(request, timeout=45) as response:
        result = json.load(response)[0]
    if result["status"] != "SUCCESS":
        raise SystemExit(f"Statistics Canada returned {result['status']}; kept the saved CPI file")
    data = {p["refPer"][:7]: p["value"] for p in result["object"]["vectorDataPoint"]
            if p["refPer"][:7] >= START and p["value"] is not None}
    months = sorted(data)
    first, last = months[0], months[-1]
    expected = (int(last[:4]) - 2005) * 12 + int(last[5:])
    old = json.loads(OUT.read_text(encoding="utf-8"))["data"] if OUT.exists() else {}
    if first != START or len(months) != expected or len(months) < len([k for k in old if len(k) == 7]):
        raise SystemExit("CPI months missing; kept the saved CPI file")
    out = {"source": "Statistics Canada, table 18-10-0004-01, monthly, all-items, Canada, not seasonally adjusted, 2002=100",
           "last_month": last, "data": {m: data[m] for m in months}}
    OUT.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"CPI: {len(months)} months, {first} to {last}, latest {data[last]}")


if __name__ == "__main__":
    main()
