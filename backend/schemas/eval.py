from pydantic import BaseModel
from typing import Optional, List

class EvalTokenRequest(BaseModel):
    diet: str = "veg" # veg, jain, eggetarian, nonveg
    allergens: Optional[List[str]] = []
    city: str = "Bengaluru"
    budget: Optional[float] = 500.0

class EvalTokenResponse(BaseModel):
    token: str
