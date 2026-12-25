from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.user import User
from backend.schemas.profile import UserProfileResponse, UserProfileUpdateRequest
from backend.services.auth import get_current_user

router = APIRouter(prefix="/api/profile", tags=["profile"])

@router.get("", response_model=UserProfileResponse)
def get_profile(current_user: User = Depends(get_current_user)):
    return UserProfileResponse(
        id=current_user.id,
        name=current_user.name,
        email=current_user.email,
        delivery_address=current_user.delivery_address or "",
        city=current_user.city or "Bengaluru",
        lat=current_user.lat,
        lng=current_user.lng,
        diet=current_user.diet,
        allergens=current_user.allergens or [],
        budget=current_user.budget,
        preferred_spice_level=current_user.preferred_spice_level
    )

@router.put("", response_model=UserProfileResponse)
def update_profile(
    req: UserProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if req.name is not None:
        current_user.name = req.name
    if req.delivery_address is not None:
        current_user.delivery_address = req.delivery_address
    if req.city is not None:
        current_user.city = req.city
    if req.lat is not None:
        current_user.lat = req.lat
    if req.lng is not None:
        current_user.lng = req.lng
    if req.diet is not None:
        if req.diet in ["veg", "nonveg", "jain", "eggetarian"]:
            current_user.diet = req.diet
    if req.allergens is not None:
        current_user.allergens = req.allergens
    if req.budget is not None:
        current_user.budget = req.budget
    if req.preferred_spice_level is not None:
        current_user.preferred_spice_level = req.preferred_spice_level

    db.commit()
    db.refresh(current_user)

    return UserProfileResponse(
        id=current_user.id,
        name=current_user.name,
        email=current_user.email,
        delivery_address=current_user.delivery_address or "",
        city=current_user.city or "Bengaluru",
        lat=current_user.lat,
        lng=current_user.lng,
        diet=current_user.diet,
        allergens=current_user.allergens or [],
        budget=current_user.budget,
        preferred_spice_level=current_user.preferred_spice_level
    )
