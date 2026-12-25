from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session

from backend.models.user import User
from backend.models.restaurant import Restaurant, Dish
from backend.services.guardrails import validate_diet, validate_allergens
from backend.services.eta_calculator import calculate_delivery_eta

def optimize_meal(
    user: User,
    db: Session,
    num_people: int = 1,
    budget: Optional[float] = None,
    cuisine: Optional[str] = None,
    spice_preference: Optional[int] = None,
    delivery_time: Optional[int] = None,
    meal_categories: Optional[List[str]] = None
) -> Dict[str, Any]:

    if not 1 <= num_people <= 6:
        raise ValueError("num_people must be between 1 and 6.")
    if spice_preference is not None and not 1 <= spice_preference <= 5:
        raise ValueError("spice_preference must be between 1 and 5.")

    profile_budget = user.budget if user.budget is not None else 300.0 * num_people
    effective_budget = min(budget, profile_budget) if budget is not None else profile_budget
    effective_diet = user.diet or "veg"
    user_allergens = user.allergens or []

    # 1. Query candidate restaurants in user's city
    r_query = db.query(Restaurant).filter(
        Restaurant.city.ilike(f"%{user.city or 'Bengaluru'}%"),
        Restaurant.is_open == True
    )
    if cuisine:
        r_query = r_query.filter(Restaurant.cuisine.ilike(f"%{cuisine}%"))

    restaurants = r_query.all()
    best_combination = None
    best_score = -1.0

    for r in restaurants:
        dishes = db.query(Dish).filter(Dish.restaurant_id == r.id).all()
        safe_dishes = []
        for d in dishes:
            ok_diet, _ = validate_diet(d, effective_diet)
            if not ok_diet:
                continue
            ok_all, _ = validate_allergens(d, user_allergens)
            if not ok_all:
                continue
            if spice_preference is not None and d.spice_level != spice_preference:
                continue
            safe_dishes.append(d)

        if not safe_dishes:
            continue

        # Greedy combination for N people
        # Aim for 1 main item per person + 1 side/dessert per 2 people
        target_item_count = num_people + max(1, num_people // 2)
        safe_dishes_sorted = sorted(safe_dishes, key=lambda x: x.rating, reverse=True)

        selected_items = []
        current_total = 0.0

        for d in safe_dishes_sorted:
            # How many of this dish?
            needed_qty = 1
            if current_total + (d.price * needed_qty) + 30.0 <= effective_budget:
                selected_items.append({
                    "dish_id": d.id,
                    "name": d.name,
                    "quantity": needed_qty,
                    "price": d.price,
                    "item_total": d.price * needed_qty,
                    "veg_type": d.veg_type,
                    "jain_friendly": d.jain_friendly,
                    "spice_level": d.spice_level,
                    "allergens": d.allergens or [],
                    "rating": d.rating
                })
                current_total += d.price * needed_qty

            if len(selected_items) >= target_item_count:
                break

        if selected_items:
            total_with_delivery = current_total + 30.0
            if total_with_delivery <= effective_budget:
                selected_dishes = [
                    next(dish for dish in safe_dishes if dish.id == item["dish_id"])
                    for item in selected_items
                ]
                eta = calculate_delivery_eta(
                    r,
                    user.lat,
                    user.lng,
                    dishes=selected_dishes,
                    quantities=[item["quantity"] for item in selected_items],
                )
                if delivery_time is not None and eta > delivery_time:
                    continue
                score = (sum(i["rating"] for i in selected_items) / len(selected_items)) * (100.0 / (eta + 1))
                if score > best_score:
                    best_score = score
                    best_combination = {
                        "restaurant_id": r.id,
                        "restaurant_name": r.name,
                        "num_people": num_people,
                        "items": selected_items,
                        "subtotal": current_total,
                        "delivery_fee": 30.0,
                        "total_amount": total_with_delivery,
                        "remaining_budget": effective_budget - total_with_delivery,
                        "delivery_eta_minutes": eta,
                        "explanation": f"Optimized {len(selected_items)} item(s) from '{r.name}' matching {effective_diet} diet and budget ₹{effective_budget:.0f} for {num_people} person(s)."
                    }

    if not best_combination:
        return {
            "success": False,
            "message": f"Could not optimize a meal for {num_people} people within budget ₹{effective_budget:.0f} and diet constraints.",
            "suggested_action": "Try increasing your budget or expanding delivery time."
        }

    return {"success": True, "meal": best_combination}
