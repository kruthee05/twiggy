from pydantic import BaseModel
from typing import Optional, List

class DishSchema(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: List[str]
    price: float
    prep_minutes: int
    rating: float

class RestaurantSchema(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    description: Optional[str]
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int
    delivery_eta_minutes: Optional[int] = None

class RestaurantSearchRequest(BaseModel):
    query: Optional[str] = None
    cuisine: Optional[str] = None
    city: Optional[str] = None
    diet: Optional[str] = None
    excluded_allergens: Optional[List[str]] = None
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    min_rating: Optional[float] = None
    max_eta_minutes: Optional[int] = None
    spice_level: Optional[int] = None
    limit: Optional[int] = 20
