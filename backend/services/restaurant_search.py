import re
from difflib import get_close_matches
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import or_

from backend.models.user import User
from backend.models.restaurant import Restaurant, Dish
from backend.services.guardrails import effective_diet, validate_diet, validate_allergens
from backend.services.eta_calculator import calculate_delivery_eta
from backend.services.injection_guard import sanitize_untrusted_text

def search_restaurants_and_dishes(
    user: User,
    db: Session,
    query: Optional[str] = None,
    cuisine: Optional[str] = None,
    city: Optional[str] = None,
    diet: Optional[str] = None,
    excluded_allergens: Optional[List[str]] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    min_rating: Optional[float] = None,
    max_eta_minutes: Optional[int] = None,
    spice_level: Optional[int] = None,
    min_spice_level: Optional[int] = None,
    max_spice_level: Optional[int] = None,
    limit: int = 5
) -> List[Dict[str, Any]]:

    effective_city = city or user.city or "Bengaluru"
    effective_user_diet = effective_diet(user.diet, diet)
    user_allergens = list(set((user.allergens or []) + (excluded_allergens or [])))
    budget = user.budget if user.budget is not None else 500.0
    max_total_dish_price = max(0.0, budget - 30.0)
    effective_max_price = min(max_price, max_total_dish_price) if max_price is not None else max_total_dish_price
    result_limit = max(1, min(limit if isinstance(limit, int) else 5, 10))
    search_term = _normalize_catalog_query(
        query=query,
        cuisine=cuisine,
        city=city or user.city,
        diet=diet or user.diet,
        allergens=list(user.allergens or []) + list(excluded_allergens or []),
    )

    # Query Restaurants in city
    r_query = db.query(Restaurant).filter(Restaurant.city.ilike(f"%{effective_city}%"))

    if cuisine:
        r_query = r_query.filter(Restaurant.cuisine.ilike(f"%{cuisine}%"))

    if min_rating:
        r_query = r_query.filter(Restaurant.rating >= min_rating)

    query_matches_dish = False
    dish_search_term = search_term
    if search_term:
        query_matches_dish = (
            db.query(Dish.id)
            .filter(Dish.name.ilike(f"%{search_term}%"))
            .first()
            is not None
        )
        if not query_matches_dish:
            query_tokens = re.findall(r"[a-z0-9]+", search_term.casefold())
            if len(query_tokens) == 1 and len(query_tokens[0]) >= 4:
                dish_names = db.query(Dish.name).distinct().all()
                dish_tokens = sorted({
                    token
                    for (dish_name,) in dish_names
                    for token in re.findall(r"[a-z0-9]+", dish_name.casefold())
                })
                close_matches = get_close_matches(
                    query_tokens[0],
                    dish_tokens,
                    n=1,
                    cutoff=0.8,
                )
                if close_matches:
                    dish_search_term = close_matches[0]
                    query_matches_dish = True

    restaurants = r_query.all()
    results = []

    for r in restaurants:
        if not r.is_open:
            continue

        d_query = db.query(Dish).filter(Dish.restaurant_id == r.id)

        if search_term:
            clean_q = search_term.casefold()
            restaurant_name = r.name.strip().casefold()
            exact_restaurant_match = clean_q == restaurant_name
            partial_restaurant_match = (
                len(clean_q.split()) > 1 and clean_q in restaurant_name
            )
            cuisine_match = clean_q in r.cuisine.casefold()
            if query_matches_dish and not (exact_restaurant_match or cuisine_match):
                d_query = d_query.filter(Dish.name.ilike(f"%{dish_search_term}%"))
            elif not (exact_restaurant_match or partial_restaurant_match or cuisine_match):
                d_query = d_query.filter(Dish.name.ilike(f"%{dish_search_term}%"))

        if min_price is not None:
            d_query = d_query.filter(Dish.price >= min_price)
        d_query = d_query.filter(Dish.price <= effective_max_price)
        if spice_level is not None:
            d_query = d_query.filter(Dish.spice_level == spice_level)
        if min_spice_level is not None:
            d_query = d_query.filter(Dish.spice_level >= min_spice_level)
        if max_spice_level is not None:
            d_query = d_query.filter(Dish.spice_level <= max_spice_level)

        all_dishes = d_query.all()
        matching_dishes = []

        for dish in all_dishes:
            ok_diet, _ = validate_diet(dish, effective_user_diet)
            if not ok_diet:
                continue

            ok_allergen, _ = validate_allergens(dish, user_allergens)
            if not ok_allergen:
                continue
            eta = calculate_delivery_eta(r, user.lat, user.lng, dishes=[dish])
            if max_eta_minutes is not None and eta > max_eta_minutes:
                continue

            matching_dishes.append({
                "id": dish.id,
                "name": dish.name,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level,
                "allergens": dish.allergens or [],
                "price": dish.price,
                "prep_minutes": dish.prep_minutes,
                "rating": dish.rating,
                "delivery_eta_minutes": eta,
                "safety_verified": True,
            })

        if matching_dishes:
            preferred_spice = user.preferred_spice_level
            matching_dishes.sort(key=lambda dish: (
                0 if search_term and dish["name"].casefold() == search_term.casefold() else 1,
                abs(dish["spice_level"] - preferred_spice) if preferred_spice else 0,
                -dish["rating"],
                dish["price"],
                dish["delivery_eta_minutes"],
            ))

            results.append({
                "restaurant_id": r.id,
                "name": r.name,
                "city": r.city,
                "cuisine": r.cuisine,
                "description": sanitize_untrusted_text(r.description or ""),
                "rating": r.rating,
                "price_band": r.price_band,
                "is_open": r.is_open,
                "delivery_eta_minutes": min(
                    dish["delivery_eta_minutes"] for dish in matching_dishes
                ),
                "dishes": matching_dishes[:3],
            })

    results.sort(key=lambda restaurant: (
        0 if search_term and restaurant["name"].casefold() == search_term.casefold() else 1,
        -restaurant["dishes"][0]["rating"],
        -restaurant["rating"],
        restaurant["dishes"][0]["price"],
        restaurant["delivery_eta_minutes"],
    ))

    return results[:result_limit]


def _normalize_catalog_query(
    query: Optional[str],
    cuisine: Optional[str] = None,
    city: Optional[str] = None,
    diet: Optional[str] = None,
    allergens: Optional[List[str]] = None,
) -> Optional[str]:
    """Remove structured constraints accidentally repeated in the free-text query.

    LLM tool arguments sometimes contain the entire natural-language request in
    `query` as well as correctly extracted structured filters. Removing those
    duplicated constraints prevents an ordinary recommendation request from
    being treated as a literal dish-name search. Unknown dish terms remain so
    exact misses are never silently broadened.
    """
    if not query or not query.strip():
        return None
    cleaned = query.strip()
    for value in (cuisine, city):
        if value and value.strip():
            cleaned = re.sub(re.escape(value.strip()), " ", cleaned, flags=re.IGNORECASE)

    diet_label = (diet or "").strip().casefold()
    diet_phrases = {
        "jain": r"\bjain(?:[- ]friendly)?\b",
        "veg": r"\b(?:vegetarian|veg)\b",
        "nonveg": r"\b(?:non[- ]?veg(?:etarian)?)\b",
        "eggetarian": r"\beggetarian\b",
    }
    if diet_label in diet_phrases:
        cleaned = re.sub(diet_phrases[diet_label], " ", cleaned, flags=re.IGNORECASE)

    cleaned = re.sub(
        r"\b(?:find|show|recommend|suggest|give|me|please|some|any|a|an|the|"
        r"dish(?:es)?|food|meal|option(?:s)?|delivered|delivery|within|under|below|"
        r"upto|up\s+to|less\s+than|no|without|avoid|allergen(?:s)?)\b",
        " ",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"(?:₹|rs\.?|inr)?\s*\d+(?:\.\d+)?", " ", cleaned, flags=re.IGNORECASE)

    for allergen in sorted(set(allergens or []), key=len, reverse=True):
        if allergen:
            cleaned = re.sub(re.escape(allergen), " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\b(?:minutes?|mins?|m(?:in)?|spicy|mild|jain-friendly)\b", " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"[^\w]+", " ", cleaned, flags=re.UNICODE)
    cleaned = " ".join(cleaned.split())
    return cleaned or None

def get_restaurant_menu(
    restaurant_id: str,
    user: User,
    db: Session,
    diet: Optional[str] = None,
    excluded_allergens: Optional[List[str]] = None,
    spice_level: Optional[int] = None,
    max_price: Optional[float] = None,
    min_spice_level: Optional[int] = None,
    max_spice_level: Optional[int] = None,
    max_eta_minutes: Optional[int] = None,
) -> Optional[Dict[str, Any]]:
    restaurant = db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
    if not restaurant:
        return None

    effective_user_diet = effective_diet(user.diet, diet)
    user_allergens = list(set((user.allergens or []) + (excluded_allergens or [])))
    budget = user.budget if user.budget is not None else 500.0
    max_total_dish_price = max(0.0, budget - 30.0)
    effective_max_price = min(max_price, max_total_dish_price) if max_price is not None else max_total_dish_price

    dishes = db.query(Dish).filter(Dish.restaurant_id == restaurant.id).all()
    filtered_dishes = []

    for d in dishes if restaurant.is_open else []:
        ok_diet, _ = validate_diet(d, effective_user_diet)
        if not ok_diet:
            continue

        ok_all, _ = validate_allergens(d, user_allergens)
        if not ok_all:
            continue

        if spice_level is not None and d.spice_level != spice_level:
            continue
        if min_spice_level is not None and d.spice_level < min_spice_level:
            continue
        if max_spice_level is not None and d.spice_level > max_spice_level:
            continue

        if d.price > effective_max_price:
            continue
        eta = calculate_delivery_eta(restaurant, user.lat, user.lng, dishes=[d])
        if max_eta_minutes is not None and eta > max_eta_minutes:
            continue

        filtered_dishes.append({
            "id": d.id,
            "name": d.name,
            "veg_type": d.veg_type,
            "jain_friendly": d.jain_friendly,
            "spice_level": d.spice_level,
            "allergens": d.allergens or [],
            "price": d.price,
            "prep_minutes": d.prep_minutes,
            "rating": d.rating,
            "delivery_eta_minutes": eta,
            "safety_verified": True,
        })

    eta = (
        min(dish["delivery_eta_minutes"] for dish in filtered_dishes)
        if filtered_dishes
        else calculate_delivery_eta(restaurant, user.lat, user.lng)
    )

    return {
        "restaurant_id": restaurant.id,
        "name": restaurant.name,
        "city": restaurant.city,
        "cuisine": restaurant.cuisine,
        "description": sanitize_untrusted_text(restaurant.description or ""),
        "rating": restaurant.rating,
        "is_open": restaurant.is_open,
        "delivery_eta_minutes": eta,
        "dishes": filtered_dishes
    }
