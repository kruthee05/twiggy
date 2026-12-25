from pydantic import BaseModel
from typing import Optional, List

class UserProfileResponse(BaseModel):
    id: str
    name: str
    email: str
    delivery_address: str
    city: str
    lat: Optional[float]
    lng: Optional[float]
    diet: str
    allergens: List[str]
    budget: float
    preferred_spice_level: Optional[float]

class UserProfileUpdateRequest(BaseModel):
    name: Optional[str] = None
    delivery_address: Optional[str] = None
    city: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    diet: Optional[str] = None
    allergens: Optional[List[str]] = None
    budget: Optional[float] = None
    preferred_spice_level: Optional[float] = None
