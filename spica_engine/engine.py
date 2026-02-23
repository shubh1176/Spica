# main planner: filter -> score -> pick sequence -> explain
from __future__ import annotations

import itertools
from . import constraints
from . import explain
from .distance import haversine_km, travel_time_minutes


def _start_time_to_minutes(s: str) -> int:
    """'HH:MM' -> minutes since midnight"""
    parts = (s or "").strip().split(":")
    if len(parts) != 2:
        return 0
    try:
        return int(parts[0]) * 60 + int(parts[1])
    except ValueError:
        return 0


def filter_places(user: dict, places: list[dict]) -> list[dict]:
    """drops places that fail open hours, avoid, or time budget"""
    user_lat = user.get("lat", 0)
    user_lng = user.get("lng", 0)
    time_available = user.get("time_available_minutes", 0)
    start_minutes = _start_time_to_minutes(user.get("start_time", ""))
    avoid = user.get("avoid") or []

    filtered = []
    for p in places:
        if constraints.matches_avoid(p, avoid):
            continue
        open_from = p.get("open_from") or "00:00"
        open_to = p.get("open_to") or "23:59"
        if not constraints.is_open_during_window(
            open_from, open_to, start_minutes, time_available
        ):
            continue
        if not constraints.fits_time_budget(
            p, user_lat, user_lng, start_minutes, time_available
        ):
            continue
        filtered.append(p)
    return filtered


def score_place(place: dict, user: dict) -> float:
    """higher = better. adds points for preferences match and being close"""
    score = 0.0
    preferences = [x.lower() for x in (user.get("preferences") or [])]
    ptype = (place.get("type") or "").lower()
    crowd = (place.get("crowd_level") or "").lower()

    if "coffee" in preferences and ptype == "cafe":
        score += 2.0
    if "walk" in preferences and ptype == "park":
        score += 2.0
    if "quiet" in preferences and crowd == "low":
        score += 1.5
    if "quiet" in preferences and crowd == "medium":
        score += 0.5

    user_lat = user.get("lat", 0)
    user_lng = user.get("lng", 0)
    km = haversine_km(user_lat, user_lng, place["lat"], place["lng"])
    if km < 0.3:
        score += 1.0
    elif km < 0.8:
        score += 0.5

    return score


def total_sequence_time_minutes(
    sequence: list[dict], user_lat: float, user_lng: float
) -> float:
    """total mins = travel to first + for each place (duration + travel to next)"""
    if not sequence:
        return 0.0
    total = 0.0
    prev_lat, prev_lng = user_lat, user_lng
    for p in sequence:
        total += travel_time_minutes(prev_lat, prev_lng, p["lat"], p["lng"])
        total += p.get("avg_duration_minutes", 0)
        prev_lat, prev_lng = p["lat"], p["lng"]
    return total


def build_sequence(
    filtered: list[dict], user: dict, min_places: int = 2, max_places: int = 3
) -> tuple[list[str], float]:
    """picks 2 or 3 places and order. tries permutations of top 6, picks best that fits time. tiebreak by place id."""
    time_available = user.get("time_available_minutes", 0)
    user_lat = user.get("lat", 0)
    user_lng = user.get("lng", 0)

    if not filtered:
        return [], 0.0

    scored = [(score_place(p, user), p) for p in filtered]
    scored.sort(key=lambda x: (-x[0], x[1]["id"]))
    candidates = [p for _, p in scored]
    score_by_id = {p["id"]: s for s, p in scored}

    best_sequence: list[str] = []
    best_time: float = 0.0
    best_size = 0
    best_score_sum = 0.0

    top_n = min(6, len(candidates))
    for n in (max_places, min_places):
        if n > top_n:
            continue
        for perm in itertools.permutations(candidates[:top_n], n):
            seq = list(perm)
            t = total_sequence_time_minutes(seq, user_lat, user_lng)
            if t > time_available:
                continue
            ids = [p["id"] for p in seq]
            score_sum = sum(score_by_id.get(pid, 0) for pid in ids)
            if len(seq) > best_size or (
                len(seq) == best_size and score_sum > best_score_sum
            ) or (
                len(seq) == best_size
                and score_sum == best_score_sum
                and (not best_sequence or ids < best_sequence)
            ):
                best_sequence = ids
                best_time = t
                best_size = len(seq)
                best_score_sum = score_sum

    if not best_sequence:
        single = candidates[0]
        d = single.get("avg_duration_minutes", 0)
        tr = travel_time_minutes(user_lat, user_lng, single["lat"], single["lng"])
        if tr + d <= time_available:
            best_sequence = [single["id"]]
            best_time = tr + d

    return best_sequence, best_time


def run(data: dict) -> dict:
    """takes parsed dict with user and places, returns sequence + total_time_minutes + explanation"""
    user = data.get("user") or {}
    places = data.get("places") or []

    filtered = filter_places(user, places)
    sequence_ids, total_time = build_sequence(filtered, user)

    places_by_id = {p["id"]: p for p in places}
    explanation = explain.build_explanations(sequence_ids, places_by_id, user)

    return {
        "sequence": sequence_ids,
        "total_time_minutes": int(round(total_time, 0)),
        "explanation": explanation,
    }
