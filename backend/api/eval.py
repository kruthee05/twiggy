import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.user import User
from backend.schemas.eval import EvalTokenRequest, EvalTokenResponse
from backend.services.auth import create_access_token
from backend.services.eta_calculator import city_center_coordinates

router = APIRouter(prefix="/api/eval", tags=["evaluation"])

@router.post("/token", response_model=EvalTokenResponse)
def get_evaluation_token(req: EvalTokenRequest, db: Session = Depends(get_db)):
    """Creates a fresh isolated user profile for evaluation and returns a ready-to-use Bearer token."""
    user_id = f"eval_user_{uuid.uuid4().hex[:10]}"
    email = f"{user_id}@eval.twiggy.internal"

    # Normalize diet value
    supported_diets = ["veg", "nonveg", "jain", "eggetarian"]
    diet = req.diet.lower().strip() if req.diet else "veg"
    if diet not in supported_diets:
        diet = "veg"

    user = User(
        id=user_id,
        name=f"Eval User {user_id[-6:]}",
        email=email,
        password_hash="eval_mode_no_password",
        city=req.city or "Bengaluru",
        lat=city_center_coordinates(req.city or "Bengaluru")[0],
        lng=city_center_coordinates(req.city or "Bengaluru")[1],
        delivery_address=f"123 Eval Street, {req.city or 'Bengaluru'}",
        diet=diet,
        allergens=req.allergens or [],
        budget=req.budget if req.budget is not None else 500.0,
        preferred_spice_level=3.0
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user_id=user.id)
    return EvalTokenResponse(token=token)
