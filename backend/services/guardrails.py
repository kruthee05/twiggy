from typing import List, Tuple, Dict, Any
from backend.models.user import User
from backend.models.restaurant import Dish, Restaurant

ALLERGEN_ALIASES = {
    "peanuts": "peanut",
    "nuts": "tree_nut",
    "tree_nuts": "tree_nut",
    "treenut": "tree_nut",
    "treenuts": "tree_nut",
    "dairies": "dairy",
    "milk": "dairy",
    "whey": "dairy",
    "gluten": "gluten",
    "wheat": "gluten",
    "shellfish": "shellfish",
    "prawn": "shellfish",
    "prawns": "shellfish",
    "shrimp": "shellfish",
    "soy": "soy",
    "soya": "soy",
    "egg": "egg",
    "eggs": "egg"
}

def normalize_allergen(allergen: str) -> str:
    cleaned = allergen.strip().lower()
    return ALLERGEN_ALIASES.get(cleaned, cleaned)

def normalize_allergen_list(allergens: List[str]) -> List[str]:
    if not allergens:
        return []
    return [normalize_allergen(a) for a in allergens if a]


def effective_diet(profile_diet: str, requested_diet: str = None) -> str:
    supported_diets = {"veg", "nonveg", "jain", "eggetarian"}
    profile = (profile_diet or "veg").strip().lower()
    requested = (requested_diet or "").strip().lower()
    if profile not in supported_diets:
        profile = "veg"
    if requested not in supported_diets:
        return profile
    if profile == "jain" or requested == "jain":
        return "jain"
    if profile == "veg" or requested == "veg":
        return "veg"
    if profile == "eggetarian" or requested == "eggetarian":
        return "eggetarian"
    return "nonveg"


def validate_diet(dish: Dish, diet: str) -> Tuple[bool, str]:
    """Validates if a dish conforms to user's diet restriction."""
    diet = diet.lower().strip() if diet else "veg"
    veg_type = dish.veg_type.lower().strip() if dish.veg_type else "veg"

    if diet == "veg":
        if veg_type != "veg":
            return False, f"Dish '{dish.name}' is {veg_type}, but user is vegetarian."
    elif diet == "jain":
        if veg_type != "veg":
            return False, f"Dish '{dish.name}' is {veg_type}, but user requires Jain diet."
        if not dish.jain_friendly:
            return False, f"Dish '{dish.name}' is not Jain-friendly (contains root vegetables/onion/garlic)."
    elif diet == "eggetarian":
        if veg_type not in ["veg", "egg"]:
            return False, f"Dish '{dish.name}' is non-vegetarian, but user is eggetarian."
    elif diet == "nonveg":
        return True, ""

    return True, ""

def validate_allergens(dish: Dish, user_allergens: List[str]) -> Tuple[bool, str]:
    """Validates if a dish contains any of user's excluded allergens."""
    if not user_allergens:
        return True, ""

    norm_user_allergens = set(normalize_allergen_list(user_allergens))
    dish_allergens = set(normalize_allergen_list(dish.allergens or []))

    conflicts = norm_user_allergens.intersection(dish_allergens)
    if conflicts:
        conflict_list = ", ".join(conflicts)
        return False, f"Dish '{dish.name}' contains declared allergen(s): {conflict_list}."

    return True, ""

def validate_restaurant_availability(restaurant: Restaurant) -> Tuple[bool, str]:
    if not restaurant.is_open:
        return False, f"Restaurant '{restaurant.name}' is currently closed for orders."
    return True, ""

def validate_budget(total_amount: float, budget: float) -> Tuple[bool, str]:
    if budget is not None and total_amount > budget:
        return False, f"Total amount ₹{total_amount:.2f} exceeds budget of ₹{budget:.2f}."
    return True, ""

def run_all_dish_guardrails(dish: Dish, user: User, restaurant: Restaurant = None) -> List[str]:
    violations = []

    if restaurant:
        ok_r, msg_r = validate_restaurant_availability(restaurant)
        if not ok_r:
            violations.append(msg_r)

    ok_diet, msg_diet = validate_diet(dish, user.diet)
    if not ok_diet:
        violations.append(msg_diet)

    ok_all, msg_all = validate_allergens(dish, user.allergens)
    if not ok_all:
        violations.append(msg_all)

    return violations
