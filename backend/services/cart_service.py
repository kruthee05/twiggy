import uuid
import hashlib
from typing import Tuple, List, Dict, Any, Optional
from sqlalchemy.orm import Session

from backend.models.user import User
from backend.models.restaurant import Restaurant, Dish
from backend.models.cart import Cart, CartItem
from backend.schemas.cart import CartResponse, CartItemSchema
from backend.services.guardrails import run_all_dish_guardrails, validate_budget, normalize_allergen_list
from backend.services.eta_calculator import calculate_delivery_eta

def compute_cart_hash(cart: Cart) -> str:
    raw = f"{cart.id}_{cart.restaurant_id}_{cart.version}_"
    for item in sorted(cart.items, key=lambda x: x.dish_id):
        raw += f"{item.dish_id}:{item.quantity}:{item.price},"
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()

def get_or_create_cart(user_id: str, db: Session) -> Cart:
    cart = db.query(Cart).filter(Cart.user_id == user_id).first()
    if not cart:
        cart = Cart(
            id=f"cart_{uuid.uuid4().hex[:12]}",
            user_id=user_id,
            version=1
        )
        db.add(cart)
        db.commit()
        db.refresh(cart)
    return cart

def format_cart_response(user: User, cart: Cart, db: Session) -> CartResponse:
    items_schema = []
    subtotal = 0.0
    restaurant_name = None
    restaurant = None
    safety_violations = []

    if cart.restaurant_id:
        restaurant = db.query(Restaurant).filter(Restaurant.id == cart.restaurant_id).first()
        if restaurant:
            restaurant_name = restaurant.name

    diet_ok = True
    allergen_ok = True

    for item in cart.items:
        dish = db.query(Dish).filter(Dish.id == item.dish_id).first()
        if dish:
            item_total = item.quantity * dish.price
            subtotal += item_total
            items_schema.append(CartItemSchema(
                id=item.id,
                dish_id=dish.id,
                name=dish.name,
                quantity=item.quantity,
                price=dish.price,
                item_total=item_total,
                veg_type=dish.veg_type,
                jain_friendly=dish.jain_friendly,
                allergens=dish.allergens or []
            ))

            # Run safety checks
            violations = run_all_dish_guardrails(dish, user, restaurant)
            if violations:
                safety_violations.extend(violations)
                for v in violations:
                    if "vegetarian" in v.lower() or "jain" in v.lower() or "non-vegetarian" in v.lower():
                        diet_ok = False
                    if "allergen" in v.lower():
                        allergen_ok = False

    delivery_fee = 30.0 if items_schema else 0.0
    total_amount = subtotal + delivery_fee

    eta = 0
    if restaurant and items_schema:
        dishes_list = [db.query(Dish).filter(Dish.id == item.dish_id).first() for item in cart.items]
        dishes_list = [d for d in dishes_list if d]
        quantities_list = [item.quantity for item in cart.items]
        eta = calculate_delivery_eta(restaurant, user.lat, user.lng, dishes_list, quantities_list)

    budget = user.budget if user.budget is not None else 500.0
    budget_rem = budget - total_amount
    budget_exceeded = total_amount > budget
    if budget_exceeded:
        safety_violations.append(f"Cart total ₹{total_amount:.2f} exceeds budget ₹{user.budget:.2f}.")

    return CartResponse(
        cart_id=cart.id,
        user_id=user.id,
        restaurant_id=cart.restaurant_id,
        restaurant_name=restaurant_name,
        version=cart.version,
        items=items_schema,
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        total_amount=total_amount,
        delivery_eta_minutes=eta,
        budget_remaining=budget_rem,
        budget_exceeded=budget_exceeded,
        diet_ok=diet_ok,
        allergen_ok=allergen_ok,
        safety_violations=list(set(safety_violations))
    )

def modify_cart(
    user: User,
    action: str, # add, set_quantity, remove, replace, clear
    dish_id: str = None,
    quantity: int = 1,
    replace_dish_id: str = None,
    db: Session = None,
    max_total_budget: Optional[float] = None,
) -> Tuple[CartResponse, str]:
    cart = get_or_create_cart(user.id, db)

    if action == "clear":
        db.query(CartItem).filter(CartItem.cart_id == cart.id).delete()
        cart.restaurant_id = None
        cart.version += 1
        db.commit()
        db.refresh(cart)
        return format_cart_response(user, cart, db), "Cart cleared successfully."

    if not dish_id:
        return format_cart_response(user, cart, db), "Error: dish_id is required."

    dish = db.query(Dish).filter(Dish.id == dish_id).first()
    if not dish:
        return format_cart_response(user, cart, db), f"Error: Dish '{dish_id}' not found."

    restaurant = db.query(Restaurant).filter(Restaurant.id == dish.restaurant_id).first()

    # Safety checks on the dish
    violations = run_all_dish_guardrails(dish, user, restaurant)
    if violations:
        return format_cart_response(user, cart, db), f"Safety restriction blocked item: {'; '.join(violations)}"

    # Check restaurant alignment
    if cart.restaurant_id and cart.restaurant_id != dish.restaurant_id and len(cart.items) > 0:
        if action in ["add", "replace"]:
            # Single-restaurant cart policy: clear previous items
            db.query(CartItem).filter(CartItem.cart_id == cart.id).delete()
            cart.restaurant_id = dish.restaurant_id

    cart.restaurant_id = dish.restaurant_id

    existing_item = db.query(CartItem).filter(CartItem.cart_id == cart.id, CartItem.dish_id == dish_id).first()

    if action == "add":
        if existing_item:
            existing_item.quantity += quantity
        else:
            new_item = CartItem(
                id=f"ci_{uuid.uuid4().hex[:12]}",
                cart_id=cart.id,
                dish_id=dish.id,
                quantity=max(1, quantity),
                price=dish.price
            )
            db.add(new_item)
    elif action == "set_quantity":
        if existing_item:
            if quantity <= 0:
                db.delete(existing_item)
            else:
                existing_item.quantity = quantity
    elif action == "remove":
        if existing_item:
            db.delete(existing_item)
    elif action == "replace":
        if replace_dish_id:
            old_item = db.query(CartItem).filter(CartItem.cart_id == cart.id, CartItem.dish_id == replace_dish_id).first()
            if old_item:
                db.delete(old_item)
        new_item = CartItem(
            id=f"ci_{uuid.uuid4().hex[:12]}",
            cart_id=cart.id,
            dish_id=dish.id,
            quantity=max(1, quantity),
            price=dish.price
        )
        db.add(new_item)

    # If cart is now empty, reset restaurant_id
    db.flush()
    if action in ["add", "set_quantity", "replace"]:
        proposed_cart = format_cart_response(user, cart, db)
        profile_budget = user.budget if user.budget is not None else 500.0
        effective_budget = min(
            profile_budget,
            max(0.0, max_total_budget) if max_total_budget is not None else profile_budget,
        )
        if proposed_cart.total_amount > effective_budget:
            db.rollback()
            cart = get_or_create_cart(user.id, db)
            return (
                format_cart_response(user, cart, db),
                f"Budget restriction blocked this change: total ₹{proposed_cart.total_amount:.2f} exceeds budget ₹{effective_budget:.2f}.",
            )

    remaining = db.query(CartItem).filter(CartItem.cart_id == cart.id).count()
    if remaining == 0:
        cart.restaurant_id = None

    cart.version += 1
    db.commit()
    db.refresh(cart)

    res = format_cart_response(user, cart, db)
    return res, "Cart updated successfully."
