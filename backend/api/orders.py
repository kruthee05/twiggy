from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.user import User
from backend.models.cart import Cart
from backend.models.order import Order
from backend.models.restaurant import Restaurant, Dish
from backend.schemas.order import (
    OrderPreviewResponse, PlaceOrderRequest, OrderResponse, CancelOrderRequest
)
from backend.services.auth import get_current_user
from backend.services.cart_service import get_or_create_cart, format_cart_response
from backend.services.confirmation import create_order_confirmation
from backend.services.order_service import place_order, track_order, cancel_order
from backend.services.order_simulator import update_simulated_order_status

router = APIRouter(prefix="/api/orders", tags=["orders"])

@router.post("/preview", response_model=OrderPreviewResponse)
def preview_order(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    cart = get_or_create_cart(current_user.id, db)
    if not cart.items:
        raise HTTPException(status_code=400, detail="Cart is empty.")

    restaurant = db.query(Restaurant).filter(Restaurant.id == cart.restaurant_id).first()
    if not restaurant or not restaurant.is_open:
        raise HTTPException(status_code=400, detail="Restaurant is closed or unavailable.")

    conf, msg = create_order_confirmation(current_user, cart, db)
    if not conf:
        raise HTTPException(status_code=400, detail=msg)

    cart_res = format_cart_response(current_user, cart, db)
    items_list = [i.dict() for i in cart_res.items]

    return OrderPreviewResponse(
        confirmation_id=conf.id,
        cart_id=cart.id,
        cart_version=cart.version,
        restaurant_id=restaurant.id,
        restaurant_name=restaurant.name,
        items=items_list,
        subtotal=cart_res.subtotal,
        delivery_fee=cart_res.delivery_fee,
        total_amount=cart_res.total_amount,
        delivery_address=current_user.delivery_address or "Default Address",
        delivery_eta_minutes=cart_res.delivery_eta_minutes,
        expires_at=conf.expires_at,
        is_high_value=conf.is_high_value,
        requires_high_value_confirmation=conf.is_high_value
    )

@router.post("", response_model=OrderResponse)
def create_order(
    req: PlaceOrderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    order, msg = place_order(
        user=current_user,
        confirmation_id=req.confirmation_id,
        high_value_confirm=req.high_value_confirm or False,
        db=db
    )
    if not order:
        raise HTTPException(status_code=400, detail=msg)

    restaurant = db.query(Restaurant).filter(Restaurant.id == order.restaurant_id).first()
    r_name = restaurant.name if restaurant else "Restaurant"

    items_list = [
        {"dish_id": item.dish_id, "dish_name": item.dish_name, "quantity": item.quantity, "price": item.price}
        for item in order.items
    ]
    history_list = [
        {"status": h.status, "timestamp": h.timestamp.isoformat()}
        for h in order.history
    ]

    return OrderResponse(
        order_id=order.id,
        status=order.status,
        restaurant_name=r_name,
        total_amount=order.total_amount,
        delivery_address=order.delivery_address,
        delivery_eta_minutes=order.delivery_eta_minutes,
        created_at=order.created_at,
        items=items_list,
        status_history=history_list
    )

@router.get("/{order_id}", response_model=OrderResponse)
def get_order_tracking(
    order_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    order, msg = track_order(current_user.id, order_id, db)
    if not order:
        raise HTTPException(status_code=404, detail=msg)

    restaurant = db.query(Restaurant).filter(Restaurant.id == order.restaurant_id).first()
    r_name = restaurant.name if restaurant else "Restaurant"

    items_list = [
        {"dish_id": item.dish_id, "dish_name": item.dish_name, "quantity": item.quantity, "price": item.price}
        for item in order.items
    ]
    history_list = [
        {"status": h.status, "timestamp": h.timestamp.isoformat()}
        for h in order.history
    ]

    return OrderResponse(
        order_id=order.id,
        status=order.status,
        restaurant_name=r_name,
        total_amount=order.total_amount,
        delivery_address=order.delivery_address,
        delivery_eta_minutes=order.delivery_eta_minutes,
        created_at=order.created_at,
        items=items_list,
        status_history=history_list
    )

@router.get("", response_model=List[OrderResponse])
def list_user_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    orders = db.query(Order).filter(Order.user_id == current_user.id).order_by(Order.created_at.desc()).all()
    results = []
    for o in orders:
        o = update_simulated_order_status(o, db)
        restaurant = db.query(Restaurant).filter(Restaurant.id == o.restaurant_id).first()
        r_name = restaurant.name if restaurant else "Restaurant"
        items_list = [
            {"dish_id": item.dish_id, "dish_name": item.dish_name, "quantity": item.quantity, "price": item.price}
            for item in o.items
        ]
        history_list = [
            {"status": h.status, "timestamp": h.timestamp.isoformat()}
            for h in o.history
        ]
        results.append(OrderResponse(
            order_id=o.id,
            status=o.status,
            restaurant_name=r_name,
            total_amount=o.total_amount,
            delivery_address=o.delivery_address,
            delivery_eta_minutes=o.delivery_eta_minutes,
            created_at=o.created_at,
            items=items_list,
            status_history=history_list
        ))
    return results

@router.post("/{order_id}/cancel")
def cancel_user_order(
    order_id: str,
    req: CancelOrderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    ok, msg = cancel_order(current_user.id, order_id, req.reason or "User requested cancellation", db)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    return {"message": msg, "order_id": order_id, "status": "CANCELLED"}
