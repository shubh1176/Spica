# builds the explanation text for each place in the sequence
from .distance import haversine_km


def build_explanations(
    sequence: list[str],
    places_by_id: dict[str, dict],
    user: dict,
) -> dict[str, str]:
    """returns a dict place_id -> short reason string for each place in sequence"""
    preferences = (user.get("preferences") or [])[:]
    prefs_lower = [p.lower() for p in preferences]
    explanations = {}

    for i, place_id in enumerate(sequence):
        place = places_by_id.get(place_id, {})
        name = place.get("name", place_id)
        ptype = (place.get("type") or "").lower()
        crowd = (place.get("crowd_level") or "").lower()

        reasons = []

        if i == 0:
            reasons.append(_first_place_reason(place, user, prefs_lower))
        else:
            prev_id = sequence[i - 1]
            prev = places_by_id.get(prev_id, {})
            reasons.append(
                _follow_up_reason(place, prev, user, prefs_lower, i == len(sequence) - 1)
            )

        if "quiet" in prefs_lower and crowd == "low":
            reasons.append("quiet")
        if "coffee" in prefs_lower and ptype == "cafe":
            reasons.append("matches coffee preference")
        if "walk" in prefs_lower and ptype == "park":
            reasons.append("good for a walk")

        text = _to_sentence(reasons, name)
        explanations[place_id] = text

    return explanations


def _first_place_reason(place: dict, user: dict, prefs_lower: list) -> str:
    """reason for why this place is first"""
    user_lat = user.get("lat", 0)
    user_lng = user.get("lng", 0)
    km = haversine_km(user_lat, user_lng, place["lat"], place["lng"])
    if km < 0.5:
        return "nearby"
    if (place.get("crowd_level") or "").lower() == "low":
        return "quiet and nearby"
    return "chosen first"


def _follow_up_reason(
    place: dict, prev: dict, user: dict, prefs_lower: list, is_last: bool
) -> str:
    """reason for a place that is not first"""
    ptype = (place.get("type") or "").lower()
    prev_type = (prev.get("type") or "").lower()
    if is_last:
        return "fits remaining time"
    if prev_type == "park" and ptype == "cafe":
        return "next to rest after walk"
    return "next in sequence"


def _to_sentence(reasons: list, name: str) -> str:
    """turns list of reason strings into one sentence"""
    if not reasons:
        return f"{name} included in plan."
    parts = [r for r in reasons if r]
    if len(parts) == 1:
        return parts[0].capitalize() + "."
    return (parts[0].capitalize() + "; " + "; ".join(parts[1:]) + ".").replace("..", ".")
