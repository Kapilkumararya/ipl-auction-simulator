"""Team-overall scoring for Match Sim.

Batters and wicketkeepers are rated by where they bat:
  No. 1-3  -> bat_pp (powerplay)
  No. 4-5  -> bat_mid (middle overs)
  No. 6-11 -> bat_death (death overs)
All-rounders and bowlers use their player overall (ovr).
Team overall = average over all 11 slots; an empty slot (squad under 11) counts as 0.
"""
from typing import Any

XI_SIZE = 11
BATTING_ROLES = ("BAT", "WK")


def phase_for(role: str, position: int) -> str:
    if role not in BATTING_ROLES:
        return "OVR"
    if position <= 3:
        return "PP"
    if position <= 5:
        return "MID"
    return "DEATH"


_PHASE_KEY = {"PP": "bat_pp", "MID": "bat_mid", "DEATH": "bat_death"}


def slot_rating(role: str, position: int, ovr: int | None, sim_stats: dict[str, Any] | None) -> float:
    stats = sim_stats or {}
    phase = phase_for(role, position)
    if phase == "OVR":
        value = ovr if ovr is not None else stats.get("ovr")
    else:
        value = stats.get(_PHASE_KEY[phase])
        if value is None:  # older catalogs without phase columns
            value = stats.get("bat_ovr", stats.get("bat", ovr))
    try:
        return float(value) if value is not None else 0.0
    except (TypeError, ValueError):
        return 0.0


def team_overall(ratings: list[float]) -> float:
    return round(sum(ratings) / XI_SIZE, 2)
