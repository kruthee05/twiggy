import uuid
import datetime
from typing import Tuple, List, Optional, Dict, Any
from sqlalchemy import update
from sqlalchemy.orm import Session

from backend.models.user import User
from backend.models.cart import Cart, CartItem
from backend.models.restaurant import Restaurant, Dish
from backend.models.order import OrderConfirmation, Order, OrderItem, OrderStatusHistory
from backend.services.confirmation import validate_confirmation
from backend.services.cart_service import format_cart_response
from backend.services.order_simulator import update_simulated_order_status
from backend.services.guardrails import run_all_dish_guardrails

def place_order(
    user: User,
    confirmation_id: str,
    high_value_confirm: bool,
    db: Session,
    max_total_budget: Optional[float] = None,
) -> Tuple[Optional[Order], str]:
    # 1. Validate confirmation ID
    valid, msg, conf = validate_confirmation(user.id, confirmation_id, high_value_confirm, db)
    if not valid or not conf:
        return None, f"Order placement rejected: {msg}"

    # 2. Retrieve Cart
    cart = db.query(Cart).filter(Cart.id == conf.cart_id).first()
    if not cart or not cart.items:
        return None, "Order placement rejected: Cart is empty or deleted."
    if max_total_budget is not None:
        profile_budget = user.budget if user.budget is not None else 500.0
        effective_budget = min(profile_budget, max(0.0, max_total_budget))
        if conf.total_amount > effective_budget:
            return None, (
                f"Order placement rejected: total ₹{conf.total_amount:.2f} "
                f"exceeds requested budget ₹{effective_budget:.2f}."
            )

    # 3. Retrieve Restaurant & Revalidate
    restaurant = db.query(Restaurant).filter(Restaurant.id == cart.restaurant_id).first()
    if not restaurant or not restaurant.is_open:
        return None, "Order placement rejected: Restaurant is closed or unavailable."

    # 4. Revalidate all items
    cart_res = format_cart_response(user, cart, db)
    if cart_res.safety_violations:
        return None, f"Order placement rejected due to safety violations: {'; '.join(cart_res.safety_violations)}"

    claim = db.execute(
        update(OrderConfirmation)
        .where(
            OrderConfirmation.id == conf.id,
            OrderConfirmation.user_id == user.id,
            OrderConfirmation.used.is_(False),
            OrderConfirmation.expires_at > datetime.datetime.utcnow(),
        )
        .values(used=True)
    )
    if claim.rowcount != 1:
        db.rollback()
        return None, "Order placement rejected: Confirmation ID has already been used or expired."

    # 5. Create Order atomically
    order_id = f"ORD-{uuid.uuid4().hex[:8].upper()}"
    now = datetime.datetime.utcnow()

    order = Order(
        id=order_id,
        user_id=user.id,
        restaurant_id=restaurant.id,
        status="PLACED",
        total_amount=cart_res.total_amount,
        delivery_address=user.delivery_address or "Default Address",
        delivery_eta_minutes=cart_res.delivery_eta_minutes,
        created_at=now,
        updated_at=now
    )
    db.add(order)

    # Order items
    for ci in cart.items:
        dish = db.query(Dish).filter(Dish.id == ci.dish_id).first()
        dish_name = dish.name if dish else ci.dish_id
        oi = OrderItem(
            id=f"oi_{uuid.uuid4().hex[:12]}",
            order_id=order_id,
            dish_id=ci.dish_id,
            dish_name=dish_name,
            quantity=ci.quantity,
            price=ci.price
        )
        db.add(oi)

    # Initial status history
    osh = OrderStatusHistory(
        id=f"osh_{uuid.uuid4().hex[:12]}",
        order_id=order_id,
        status="PLACED",
        timestamp=now
    )
    db.add(osh)

    # Clear user cart
    db.query(CartItem).filter(CartItem.cart_id == cart.id).delete()
    cart.restaurant_id = None
    cart.version += 1

    db.commit()
    db.refresh(order)

    return order, "Order placed successfully!"

def track_order(user_id: str, order_id: str, db: Session) -> Tuple[Optional[Order], str]:
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        return None, f"Order '{order_id}' not found."

    if order.user_id != user_id:
        return None, "Unauthorized: Order belongs to another user."

    # Update simulated status
    order = update_simulated_order_status(order, db)
    return order, "Order tracked successfully."

def cancel_order(user_id: str, order_id: str, reason: str, db: Session) -> Tuple[bool, str]:
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        return False, f"Order '{order_id}' not found."

    if order.user_id != user_id:
        return False, "Unauthorized access to order."

    order = update_simulated_order_status(order, db)

    if order.status in ["DELIVERED", "CANCELLED"]:
        return False, f"Cannot cancel order in terminal state '{order.status}'."

    if order.status == "OUT_FOR_DELIVERY":
        return False, "Cannot cancel order once it is out for delivery."

    now = datetime.datetime.utcnow()
    order.status = "CANCELLED"
    order.updated_at = now

    osh = OrderStatusHistory(
        id=f"osh_{uuid.uuid4().hex[:12]}",
        order_id=order.id,
        status="CANCELLED",
        timestamp=now
    )
    db.add(osh)
    db.commit()

    return True, f"Order '{order_id}' cancelled successfully."
