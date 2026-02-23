# distance between two points (haversine) and travel time
import math

EARTH_RADIUS_KM = 6371.0
WALKING_SPEED_KMH = 5.0


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """returns distance in km between two lat/lng points"""
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlng / 2) ** 2
    )
    c = 2 * math.asin(math.sqrt(a))
    return EARTH_RADIUS_KM * c


def travel_time_minutes(
    lat1: float, lng1: float, lat2: float, lng2: float, speed_kmh: float = WALKING_SPEED_KMH
) -> float:
    """gives travel time in minutes between two points at given speed"""
    km = haversine_km(lat1, lng1, lat2, lng2)
    hours = km / speed_kmh
    return hours * 60.0
