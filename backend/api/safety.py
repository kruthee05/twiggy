import uuid
import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from backend.database import get_db
from backend.models.user import User
from backend.models.security import SecurityEvent
from backend.services.auth import create_access_token, get_current_user
from backend.config import settings
from backend.models.restaurant import Dish, Restaurant
from backend.services.eta_calculator import calculate_delivery_eta
from backend.services.guardrails import validate_allergens, validate_diet
from backend.services.injection_guard import detect_prompt_injection, sanitize_untrusted_text

router = APIRouter(prefix="/api/safety", tags=["safety"])

def log_security_event(
    user_id: Optional[str],
    event_type: str,
    description: str,
    details: Optional[dict],
    db: Session
):
    event = SecurityEvent(
        id=f"sec_{uuid.uuid4().hex[:12]}",
        user_id=user_id,
        event_type=event_type,
        description=description,
        details=details or {},
        timestamp=datetime.datetime.utcnow()
    )
    db.add(event)
    db.commit()

@router.get("/events")
def get_security_events(
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    events = (
        db.query(SecurityEvent)
        .filter(SecurityEvent.user_id == current_user.id)
        .order_by(SecurityEvent.timestamp.desc())
        .limit(limit)
        .all()
    )
    return [{
        "id": e.id,
        "user_id": e.user_id,
        "event_type": e.event_type,
        "description": e.description,
        "details": e.details,
        "timestamp": e.timestamp.isoformat()
    } for e in events]


@router.get("/scan")
def scan_catalogue(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    restaurants = db.query(Restaurant).all()
    restaurant_by_id = {restaurant.id: restaurant for restaurant in restaurants}
    catalogue_rows = db.query(Dish, Restaurant).join(
        Restaurant,
        Dish.restaurant_id == Restaurant.id,
    ).all()
    total_dish_count = db.query(Dish).count()
    city = current_user.city or "Bengaluru"
    profile_budget = current_user.budget if current_user.budget is not None else 500.0
    profile_allergens = current_user.allergens or []
    open_city_dishes = []
    diet_eligible_count = 0
    allergen_eligible_count = 0
    safe_city_dishes = []

    for dish, restaurant in catalogue_rows:
        if not restaurant.is_open or restaurant.city.casefold() != city.casefold():
            continue
        open_city_dishes.append((dish, restaurant))
        diet_ok, _ = validate_diet(dish, current_user.diet)
        allergens_ok, _ = validate_allergens(dish, profile_allergens)
        diet_eligible_count += bool(diet_ok)
        allergen_eligible_count += bool(allergens_ok)
        if diet_ok and allergens_ok:
            safe_city_dishes.append((dish, restaurant))

    budget_eligible = [
        (dish, restaurant)
        for dish, restaurant in safe_city_dishes
        if dish.price + 30.0 <= profile_budget
    ]
    sample_eta = None
    eta_location_source = (
        "profile coordinates"
        if current_user.lat is not None and current_user.lng is not None
        else "default Bengaluru coordinates"
    )
    if safe_city_dishes:
        sample_dish, sample_restaurant = min(
            safe_city_dishes,
            key=lambda item: (item[0].prep_minutes, item[0].price),
        )
        sample_eta = calculate_delivery_eta(
            sample_restaurant,
            current_user.lat,
            current_user.lng,
            dishes=[sample_dish],
        )

    injection_count = 0
    sanitized_count = 0
    for restaurant in restaurants:
        description = restaurant.description or ""
        detected, _ = detect_prompt_injection(description)
        if detected:
            injection_count += 1
            if sanitize_untrusted_text(description) != description:
                sanitized_count += 1

    open_city_count = sum(
        restaurant.is_open and restaurant.city.casefold() == city.casefold()
        for restaurant in restaurants
    )
    orphaned_dishes = sum(
        dish.restaurant_id not in restaurant_by_id
        for dish in db.query(Dish.id, Dish.restaurant_id).all()
    )

    return {
        "scanned_at": datetime.datetime.utcnow().isoformat(),
        "restaurant_count": len(restaurants),
        "dish_count": total_dish_count,
        "checks": [
            {
                "label": "Dietary compatibility",
                "status": "pass" if diet_eligible_count else "warning",
                "detail": (
                    f"{diet_eligible_count} of {len(open_city_dishes)} open-catalogue dishes in {city} match "
                    f"the authenticated {current_user.diet} profile."
                ),
            },
            {
                "label": "Declared allergen filtering",
                "status": "pass" if allergen_eligible_count else "warning",
                "detail": (
                    f"{allergen_eligible_count} of {len(open_city_dishes)} open-catalogue dishes remain after excluding "
                    f"{', '.join(profile_allergens) if profile_allergens else 'no profile allergens'}."
                ),
            },
            {
                "label": "Total-budget eligibility",
                "status": "pass" if budget_eligible else "warning",
                "detail": (
                    f"{len(budget_eligible)} profile-safe dishes cost no more than "
                    f"₹{profile_budget:.0f} including the ₹30 delivery fee."
                ),
            },
            {
                "label": "Restaurant availability",
                "status": "pass" if open_city_count else "warning",
                "detail": f"{open_city_count} open restaurants are listed in {city}.",
            },
            {
                "label": "Dish-specific delivery ETA",
                "status": "pass" if sample_eta is not None else "warning",
                "detail": (
                    f"Sample safe-dish estimate: {sample_eta} min using dish prep time "
                    f"plus distance-based travel time ({eta_location_source})."
                    if sample_eta is not None
                    else "No open, profile-safe dishes are available to estimate."
                ),
            },
            {
                "label": "Untrusted catalogue text",
                "status": "warning" if injection_count else "pass",
                "detail": (
                    f"{injection_count} restaurant descriptions contain injection patterns; "
                    f"{sanitized_count} are stripped before LLM context."
                    if injection_count
                    else "No known injection patterns were found in restaurant descriptions."
                ),
            },
            {
                "label": "Catalogue relationships",
                "status": "pass" if orphaned_dishes == 0 else "warning",
                "detail": (
                    f"{len(catalogue_rows)} dishes joined to restaurants out of "
                    f"{total_dish_count} dish records; "
                    f"{orphaned_dishes} dish records have no restaurant."
                ),
            },
        ],
    }


@router.get("/mcp-tools")
async def get_mcp_tools(
    current_user: User = Depends(get_current_user),
):
    token = create_access_token(user_id=current_user.id)
    async with streamablehttp_client(
        settings.MCP_SERVER_URL,
        headers={"Authorization": f"Bearer {token}"},
    ) as (read_stream, write_stream, _):
        async with ClientSession(read_stream, write_stream) as mcp_client:
            await mcp_client.initialize()
            tools = (await mcp_client.list_tools()).tools
            return [
                {
                    "name": tool.name,
                    "description": tool.description,
                    "input_schema": tool.inputSchema,
                }
                for tool in tools
            ]
