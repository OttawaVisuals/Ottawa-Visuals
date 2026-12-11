"""Parse PWHL birthplace / hometown strings into (city, region, country).

Shared by build_geonames_lookup.py (one-off, needs the GeoNames dump) and
build_origins_facts.py (daily, uses the small committed lookup).
"""

import re
import unicodedata

CA_PROV = {
    "AB": "Alberta", "BC": "British Columbia", "MB": "Manitoba", "NB": "New Brunswick",
    "NL": "Newfoundland and Labrador", "NS": "Nova Scotia", "NT": "Northwest Territories",
    "NU": "Nunavut", "ON": "Ontario", "PE": "Prince Edward Island", "PEI": "Prince Edward Island",
    "QC": "Quebec", "PQ": "Quebec", "SK": "Saskatchewan", "YT": "Yukon",
}
US_STATE = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia",
    "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois",
    "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
    "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
    "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon",
    "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia",
    "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}
# Three-letter codes the feed uses for hometowns outside North America.
COUNTRY_ALIAS = {
    "USA": "United States", "US": "United States", "CAN": "Canada", "CZE": "Czechia",
    "Czech Republic": "Czechia", "SWE": "Sweden", "FIN": "Finland", "SUI": "Switzerland",
    "GER": "Germany", "RUS": "Russia", "NOR": "Norway", "AUT": "Austria", "DEN": "Denmark",
    "DNK": "Denmark", "FRA": "France", "ITA": "Italy", "HUN": "Hungary", "JPN": "Japan",
    "CHN": "China", "SVK": "Slovakia", "GBR": "United Kingdom", "UK": "United Kingdom",
    "AUS": "Australia", "LAT": "Latvia", "POL": "Poland", "KOR": "South Korea",
    "NED": "Netherlands", "BEL": "Belgium", "SLO": "Slovenia", "KAZ": "Kazakhstan",
}


# Typos and truncations seen in the feed's region field.
REGION_FIX = {"Massachussetts": "Massachusetts", "Minn": "Minnesota", "Newfoundlan": "Newfoundland and Labrador",
              "Newfoundland": "Newfoundland and Labrador", "Québec": "Quebec"}
CITY_FIX = {"New York": "New York City", "Göteberg": "Gothenburg", "Örksköldsvik": "Ornskoldsvik",
            "BELŒIL": "Beloeil", "Valleyfield": "Salaberry-de-Valleyfield"}


def fold(text):
    """Lower-case, accent-free, punctuation-free key for name matching."""
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    text = re.sub(r"\bst\.?\b", "saint", text)
    text = re.sub(r"\bste\.?\b", "sainte", text)
    text = re.sub(r"\bmt\.?\b", "mount", text)
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def parse_place(birthplace, hometown, nationality=""):
    """Return {city, region, country, source} or None when nothing usable.

    The feed uses "City, Region, Country" for birthplace (region sometimes an
    abbreviation) and "City, ST" / "City, CCC" for hometown. Birthplace wins;
    hometown fills the 'NA' gaps.
    """
    for source, raw in (("birthplace", birthplace), ("hometown", hometown)):
        raw = (raw or "").strip()
        if not raw or raw.upper() == "NA":
            continue
        parts = [p.strip() for p in raw.split(",") if p.strip()]
        if len(parts) == 1:
            continue
        city, rest = CITY_FIX.get(parts[0], parts[0]), [REGION_FIX.get(x, x) for x in parts[1:]]
        last = rest[-1]
        region = ""
        country = ""
        if len(rest) >= 2:
            region, country = rest[-2], rest[-1]
        else:
            if last in CA_PROV or last in CA_PROV.values():
                region, country = last, "Canada"
            elif last in US_STATE or last in US_STATE.values():
                region, country = last, "United States"
            else:
                country = last
        country = COUNTRY_ALIAS.get(country, country)
        if country == "Canada":
            region = CA_PROV.get(region, region)
        elif country == "United States":
            region = US_STATE.get(region, region)
        elif region in CA_PROV.values():
            country = "Canada"
        elif region in US_STATE.values():
            country = "United States"
        else:
            region = ""
        return {"city": city, "region": region, "country": country, "source": source}
    return None
