from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.user import User
from backend.schemas.restaurant import RestaurantSearchRequest, RestaurantSchema
from backend.services.auth import get_current_user
from backend.services.restaurant_search import search_restaurants_and_dishes, get_restaurant_menu

router = APIRouter(prefix="/api/restaurants", tags=["restaurants"])

@router.get("/search")
def search(
    query: Optional[str] = None,
    cuisine: Optional[str] = None,
    city: Optional[str] = None,
    diet: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    min_rating: Optional[float] = None,
    max_eta: Optional[int] = None,
    spice_level: Optional[int] = None,
    min_spice_level: Optional[int] = None,
    max_spice_level: Optional[int] = None,
    limit: int = 5,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    results = search_restaurants_and_dishes(
        user=current_user,
        db=db,
        query=query,
        cuisine=cuisine,
        city=city,
        diet=diet,
        min_price=min_price,
        max_price=max_price,
        min_rating=min_rating,
        max_eta_minutes=max_eta,
        spice_level=spice_level,
        min_spice_level=min_spice_level,
        max_spice_level=max_spice_level,
        limit=limit
    )
    return {"results": results, "count": len(results)}

@router.get("/{restaurant_id}/menu")
def menu(
    restaurant_id: str,
    diet: Optional[str] = None,
    spice_level: Optional[int] = None,
    min_spice_level: Optional[int] = None,
    max_spice_level: Optional[int] = None,
    max_price: Optional[float] = None,
    max_eta: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    res = get_restaurant_menu(
        restaurant_id=restaurant_id,
        user=current_user,
        db=db,
        diet=diet,
        spice_level=spice_level,
        max_price=max_price,
        min_spice_level=min_spice_level,
        max_spice_level=max_spice_level,
        max_eta_minutes=max_eta,
    )
    if not res:
        raise HTTPException(status_code=404, detail=f"Restaurant '{restaurant_id}' not found.")
    return res
