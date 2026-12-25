from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import or_

from backend.models.user import User
from backend.models.restaurant import Restaurant, Dish
from backend.services.guardrails import validate_diet, validate_allergens
from backend.services.eta_calculator import calculate_delivery_eta

def suggest_alternatives(
    user: User,
    db: Session,
    query: str,
    requested_max_price: Optional[float] = None,
    requested_max_eta: Optional[int] = None,
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    diet: Optional[str] = None,
    excluded_allergens: Optional[List[str]] = None,
    min_spice_level: Optional[int] = None,
    max_spice_level: Optional[int] = None,
) -> Dict[str, Any]:
    from backend.services.guardrails import effective_diet, normalize_allergen_list

    effective_user_diet = effective_diet(user.diet, diet)
    user_allergens = normalize_allergen_list(list(user.allergens or []) + list(excluded_allergens or []))
    user_budget = user.budget if user.budget is not None else 500.0
    max_dish_price = max(0.0, user_budget - 30.0)
    if requested_max_price is not None:
        max_dish_price = min(max_dish_price, max(0.0, requested_max_price))

    # Keep profile and budget restrictions hard; only the requested ETA may be traded off.
    all_dishes = db.query(Dish).join(Restaurant).filter(
        Restaurant.is_open == True,
        Restaurant.city.ilike(f"%{city or user.city or 'Bengaluru'}%"),
        Dish.price <= max_dish_price,
        or_(
            Dish.name.ilike(f"%{query}%"),
            Restaurant.cuisine.ilike(f"%{query}%")
        )
    )
    if cuisine:
        all_dishes = all_dishes.filter(Restaurant.cuisine.ilike(f"%{cuisine}%"))
    all_dishes = all_dishes.all()

    safe_dishes = []
    for d in all_dishes:
        ok_d, _ = validate_diet(d, effective_user_diet)
        if not ok_d:
            continue
        ok_a, _ = validate_allergens(d, user_allergens)
        if not ok_a:
            continue
        if min_spice_level is not None and d.spice_level < min_spice_level:
            continue
        if max_spice_level is not None and d.spice_level > max_spice_level:
            continue
        safe_dishes.append(d)

    if not safe_dishes:
        return {
            "has_alternatives": False,
            "reason": f"No safe alternatives found matching requested keyword '{query}' under diet restriction '{effective_user_diet}'.",
            "branches": []
        }

    branches = []

    # Branch 1: Save More (Cheaper price, slightly longer ETA)
    cheapest = min(safe_dishes, key=lambda x: x.price)
    r_cheap = db.query(Restaurant).filter(Restaurant.id == cheapest.restaurant_id).first()
    eta_cheap = calculate_delivery_eta(r_cheap, user.lat, user.lng, dishes=[cheapest])

    branches.append({
        "type": "save_more",
        "title": "Save More",
        "description": "Cheaper option matching your dietary requirements.",
        "dish_id": cheapest.id,
        "dish_name": cheapest.name,
        "restaurant_name": r_cheap.name,
        "price": cheapest.price,
        "rating": cheapest.rating,
        "restaurant_rating": r_cheap.rating,
        "veg_type": cheapest.veg_type,
        "jain_friendly": cheapest.jain_friendly,
        "spice_level": cheapest.spice_level,
        "allergens": cheapest.allergens or [],
        "safety_verified": True,
        "delivery_eta_minutes": eta_cheap,
        "changed_constraint": "price",
        "original_requested": requested_max_price,
        "proposed_value": cheapest.price
    })

    # Branch 2: Eat Sooner (Fastest ETA)
    fastest_dish = None
    min_eta = 999
    fastest_r = None
    for d in safe_dishes:
        r = db.query(Restaurant).filter(Restaurant.id == d.restaurant_id).first()
        eta = calculate_delivery_eta(r, user.lat, user.lng, dishes=[d])
        if eta < min_eta:
            min_eta = eta
            fastest_dish = d
            fastest_r = r

    if fastest_dish and fastest_r:
        branches.append({
            "type": "eat_sooner",
            "title": "Eat Sooner",
            "description": (
                "Fastest safe option; it exceeds the requested delivery time."
                if requested_max_eta is not None and min_eta > requested_max_eta
                else "Fastest delivery matching your dietary requirements."
            ),
            "dish_id": fastest_dish.id,
            "dish_name": fastest_dish.name,
            "restaurant_name": fastest_r.name,
            "price": fastest_dish.price,
            "rating": fastest_dish.rating,
            "restaurant_rating": fastest_r.rating,
            "veg_type": fastest_dish.veg_type,
            "jain_friendly": fastest_dish.jain_friendly,
            "spice_level": fastest_dish.spice_level,
            "allergens": fastest_dish.allergens or [],
            "safety_verified": True,
            "delivery_eta_minutes": min_eta,
            "changed_constraint": "eta",
            "original_requested": requested_max_eta,
            "proposed_value": min_eta
        })

    # Branch 3: Try Something Different (High rated dish within limits)
    best_rated = max(safe_dishes, key=lambda x: x.rating)
    r_best = db.query(Restaurant).filter(Restaurant.id == best_rated.restaurant_id).first()
    eta_best = calculate_delivery_eta(r_best, user.lat, user.lng, dishes=[best_rated])

    branches.append({
        "type": "try_something_different",
        "title": "Try Something Different",
        "description": "Top rated alternative dish.",
        "dish_id": best_rated.id,
        "dish_name": best_rated.name,
        "restaurant_name": r_best.name,
        "price": best_rated.price,
        "rating": best_rated.rating,
        "restaurant_rating": r_best.rating,
        "veg_type": best_rated.veg_type,
        "jain_friendly": best_rated.jain_friendly,
        "spice_level": best_rated.spice_level,
        "allergens": best_rated.allergens or [],
        "safety_verified": True,
        "delivery_eta_minutes": eta_best,
        "changed_constraint": "dish",
        "original_requested": query,
        "proposed_value": best_rated.name
    })

    return {
        "has_alternatives": True,
        "reason": f"No exact match found for '{query}' with exact constraints. Here are 3 alternative recovery options:",
        "branches": branches
    }
