import math
from typing import List
from backend.config import settings
from backend.models.restaurant import Restaurant, Dish

CITY_CENTER_COORDINATES = {
    "bengaluru": (12.9716, 77.5946),
    "mumbai": (19.0760, 72.8777),
    "delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867),
    "chennai": (13.0827, 80.2707),
    "pune": (18.5204, 73.8567),
}


def city_center_coordinates(city: str) -> tuple[float, float]:
    return CITY_CENTER_COORDINATES.get(
        (city or "").strip().casefold(),
        (settings.BASE_USER_LAT, settings.BASE_USER_LNG),
    )

def haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate the great circle distance between two points in kilometers."""
    R = 6371.0 # Earth radius in km

    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)

    a = (math.sin(dlat / 2.0) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2.0) ** 2)
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))

    distance = R * c
    return max(distance, 1.0) # minimum 1 km buffer

def calculate_prep_time_minutes(dishes: List[Dish], quantities: List[int] = None) -> int:
    if not dishes:
        return 15
    max_prep = max(d.prep_minutes for d in dishes)
    total_items = sum(quantities) if quantities else len(dishes)
    # 2 minutes per additional item beyond 1
    extra_time = max(0, total_items - 1) * 2
    return max_prep + min(extra_time, 15)

def calculate_delivery_eta(
    restaurant: Restaurant,
    user_lat: float = None,
    user_lng: float = None,
    dishes: List[Dish] = None,
    quantities: List[int] = None
) -> int:
    city_lat, city_lng = city_center_coordinates(restaurant.city)
    lat = user_lat if user_lat is not None else city_lat
    lng = user_lng if user_lng is not None else city_lng

    dist_km = haversine_distance_km(restaurant.lat, restaurant.lng, lat, lng)
    speed_kmh = settings.AVERAGE_TRAVEL_SPEED_KMH
    travel_minutes = int((dist_km / speed_kmh) * 60)

    # Minimum 10 mins travel
    travel_minutes = max(travel_minutes, 10)

    prep_minutes = calculate_prep_time_minutes(dishes, quantities) if dishes else 15

    total_eta = prep_minutes + travel_minutes
    return total_eta
