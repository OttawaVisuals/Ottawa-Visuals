"""Start times and arenas from pwhl_season_game_ids.csv."""

import re
from datetime import datetime, timedelta, timezone

# The league lists every game in Eastern time, wherever it is played.
OFFSETS = {"EST": -5, "EDT": -4}


def start_time(row):
    """UTC start of a game, or None while it is still to be announced.

    An unannounced game is "TBD" in game_status and midnight in start_time.
    """
    if row.get("game_status") == "TBD":
        return None
    text = row.get("start_time") or row.get("game_status") or ""
    m = re.fullmatch(r"(\d{1,2}):(\d{2}) ([ap])m (E[SD]T)", text.strip(), re.I)
    if not m:
        return None
    hour = int(m[1]) % 12 + (12 if m[3].lower() == "p" else 0)
    day = datetime.strptime(row["date_played"], "%Y-%m-%d")
    zone = timezone(timedelta(hours=OFFSETS[m[4].upper()]))
    return day.replace(hour=hour, minute=int(m[2]), tzinfo=zone).astimezone(timezone.utc)


def arena(row):
    """'SAP Center | San Jose' -> 'SAP Center, San Jose'; empty if unknown."""
    parts = [p.strip() for p in (row.get("venue") or "").split("|")]
    return ", ".join(p for p in parts if p and p not in ("NA", "TBD"))
