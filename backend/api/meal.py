from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.user import User
from backend.services.auth import get_current_user
from backend.services.meal_optimizer import optimize_meal

router = APIRouter(prefix="/api/meal", tags=["meal"])


class OptimizeMealRequest(BaseModel):
    num_people: int = Field(default=1, ge=1, le=6)
    budget: Optional[float] = Field(default=None, gt=0)
    cuisine: Optional[str] = None
    spice_preference: Optional[int] = Field(default=None, ge=1, le=5)
    delivery_time: Optional[int] = Field(default=None, gt=0)


@router.post("/optimize")
def optimize(
    request: OptimizeMealRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return optimize_meal(
        user=current_user,
        db=db,
        num_people=request.num_people,
        budget=request.budget,
        cuisine=request.cuisine,
        spice_preference=request.spice_preference,
        delivery_time=request.delivery_time,
    )
