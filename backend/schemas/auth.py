from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List

class SignupRequest(BaseModel):
    name: str
    email: str
    password: str = Field(min_length=8, max_length=128)
    city: Optional[str] = "Bengaluru"
    diet: Optional[str] = "veg"
    allergens: Optional[List[str]] = []
    budget: Optional[float] = 500.0

class LoginRequest(BaseModel):
    email: str
    password: str = Field(max_length=128)

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    email: str
    name: str
