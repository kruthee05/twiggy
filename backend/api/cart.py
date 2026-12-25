from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.user import User
from backend.schemas.cart import AddToCartRequest, CartResponse
from backend.services.auth import get_current_user
from backend.services.cart_service import get_or_create_cart, format_cart_response, modify_cart

router = APIRouter(prefix="/api/cart", tags=["cart"])

@router.get("", response_model=CartResponse)
def view_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    cart = get_or_create_cart(current_user.id, db)
    return format_cart_response(current_user, cart, db)

@router.post("/items", response_model=CartResponse)
def update_cart_items(
    req: AddToCartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    res, msg = modify_cart(
        user=current_user,
        action=req.action,
        dish_id=req.dish_id,
        quantity=req.quantity or 1,
        replace_dish_id=req.replace_dish_id,
        db=db
    )
    return res

@router.delete("", response_model=CartResponse)
def clear_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    res, msg = modify_cart(
        user=current_user,
        action="clear",
        db=db
    )
    return res
