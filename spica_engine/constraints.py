# hard filters: open hours, avoid list, time budget
from typing import Optional

from .distance import travel_time_minutes


def _time_to_minutes(s: str) -> int:
    """'HH:MM' -> minutes since midnight"""
    parts = s.strip().split(":")
    if len(parts) != 2:
        return 0
    try:
        h, m = int(parts[0]), int(parts[1])
        return h * 60 + m
    except ValueError:
        return 0


def is_open_during_window(
    open_from: str, open_to: str, start_minutes: int, window_minutes: int
) -> bool:
    """true if place is open at some point during the user's visit window"""
    open_start = _time_to_minutes(open_from)
    open_end = _time_to_minutes(open_to)
    visit_start = start_minutes
    visit_end = start_minutes + window_minutes

    if open_end >= open_start:
        return visit_start < open_end and visit_end > open_start
    # overnight hours e.g. 22:00 to 02:00
    return visit_end > open_start or visit_start < open_end


def matches_avoid(place: dict, avoid: list) -> bool:
    """true if we should skip this place (e.g. user said avoid crowded and place is high crowd)"""
    if not avoid:
        return False
    avoid_lower = [a.lower() for a in avoid]
    if "crowded" in avoid_lower and (place.get("crowd_level") or "").lower() == "high":
        return True
    return False


def fits_time_budget(
    place: dict,
    user_lat: float,
    user_lng: float,
    start_minutes: int,
    time_available_minutes: int,
    travel_from_lat: Optional[float] = None,
    travel_from_lng: Optional[float] = None,
) -> bool:
    """true if we can get there and spend avg_duration there within time_available (travel from user or from travel_from_*)"""
    from_lat = travel_from_lat if travel_from_lat is not None else user_lat
    from_lng = travel_from_lng if travel_from_lng is not None else user_lng
    travel_mins = travel_time_minutes(from_lat, from_lng, place["lat"], place["lng"])
    duration = place.get("avg_duration_minutes", 0)
    return travel_mins + duration <= time_available_minutes
