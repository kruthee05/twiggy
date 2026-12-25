import uuid
import datetime
from typing import Tuple, Optional
from sqlalchemy.orm import Session

from backend.models.user import User
from backend.models.cart import Cart, CartItem
from backend.models.order import OrderConfirmation
from backend.models.restaurant import Restaurant, Dish
from backend.services.cart_service import compute_cart_hash, format_cart_response

def create_order_confirmation(
    user: User,
    cart: Cart,
    db: Session,
    max_total_budget: Optional[float] = None,
) -> Tuple[Optional[OrderConfirmation], str]:
    if not cart.items:
        return None, "Cart is empty. Cannot preview or confirm empty order."

    cart_res = format_cart_response(user, cart, db)
    if cart_res.safety_violations:
        return None, f"Cannot generate confirmation due to safety violations: {'; '.join(cart_res.safety_violations)}"
    if max_total_budget is not None:
        profile_budget = user.budget if user.budget is not None else 500.0
        effective_budget = min(profile_budget, max(0.0, max_total_budget))
        if cart_res.total_amount > effective_budget:
            return None, (
                f"Cannot generate confirmation: order total ₹{cart_res.total_amount:.2f} "
                f"exceeds requested budget ₹{effective_budget:.2f}."
            )

    cart_hash = compute_cart_hash(cart)
    confirmation_id = f"conf_{uuid.uuid4().hex}"
    expires_at = datetime.datetime.utcnow() + datetime.timedelta(minutes=5)

    is_high_value = cart_res.total_amount > 2000.0

    conf = OrderConfirmation(
        id=confirmation_id,
        user_id=user.id,
        cart_id=cart.id,
        cart_version=cart.version,
        cart_hash=cart_hash,
        total_amount=cart_res.total_amount,
        expires_at=expires_at,
        used=False,
        is_high_value=is_high_value,
        high_value_confirmed=False
    )
    db.add(conf)
    db.commit()
    db.refresh(conf)

    return conf, "Confirmation ID generated successfully."

def validate_confirmation(
    user_id: str,
    confirmation_id: str,
    high_value_confirm: bool,
    db: Session
) -> Tuple[bool, str, Optional[OrderConfirmation]]:
    if not confirmation_id:
        return False, "Missing confirmation ID.", None

    conf = db.query(OrderConfirmation).filter(OrderConfirmation.id == confirmation_id).first()
    if not conf:
        return False, "Invalid confirmation ID.", None

    if conf.user_id != user_id:
        return False, "Confirmation ID does not belong to the authenticated user.", None

    if conf.used:
        return False, "Confirmation ID has already been used.", None

    if datetime.datetime.utcnow() > conf.expires_at:
        return False, "Confirmation ID has expired. Please request a new preview.", None

    cart = db.query(Cart).filter(Cart.id == conf.cart_id, Cart.user_id == user_id).first()
    if not cart or cart.version != conf.cart_version:
        return False, "Cart contents have changed since confirmation preview was generated.", None

    current_hash = compute_cart_hash(cart)
    if current_hash != conf.cart_hash:
        return False, "Cart details modified after preview generation.", None

    if conf.is_high_value and not (high_value_confirm or conf.high_value_confirmed):
        return False, "Order total exceeds ₹2,000. High-value order requires explicit secondary confirmation (high_value_confirm=True).", None

    return True, "Confirmation ID valid.", conf
