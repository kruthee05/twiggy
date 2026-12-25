import json
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session

from backend.models.user import User
from backend.services.restaurant_search import search_restaurants_and_dishes, get_restaurant_menu
from backend.services.cart_service import modify_cart, format_cart_response, get_or_create_cart
from backend.services.confirmation import create_order_confirmation
from backend.services.order_service import place_order, track_order, cancel_order
from backend.services.meal_optimizer import optimize_meal
from backend.services.auto_recovery import suggest_alternatives
from backend.models.restaurant import Restaurant
from backend.services.guardrails import effective_diet, normalize_allergen_list

MCP_TOOL_DEFINITIONS = [
    {
        "name": "search_restaurants",
        "description": "Search restaurants and matching dishes in Twiggy. Automatically enforces user dietary and allergen guardrails.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Dish or restaurant name keyword"},
                "cuisine": {"type": "string", "description": "Cuisine type (e.g. South Indian, Chinese, Biryani)"},
                "city": {"type": "string", "description": "Target city"},
                "diet": {"type": "string", "description": "Diet filter (veg, nonveg, jain, eggetarian)"},
                "excluded_allergens": {"type": "array", "items": {"type": "string"}, "description": "List of allergens to exclude"},
                "min_price": {"type": "number", "description": "Minimum dish price"},
                "max_price": {"type": "number", "description": "Maximum dish price"},
                "min_rating": {"type": "number", "description": "Minimum rating (1-5)"},
                "max_eta_minutes": {"type": "integer", "description": "Maximum delivery ETA in minutes"},
                "spice_level": {"type": "integer", "description": "Exact spice level (1-5)"},
                "min_spice_level": {"type": "integer", "description": "Minimum spice level (1-5)"},
                "max_spice_level": {"type": "integer", "description": "Maximum spice level (1-5)"},
                "limit": {"type": "integer", "default": 5}
            }
        }
    },
    {
        "name": "get_menu",
        "description": "Retrieve a restaurant's full menu filtered by dietary preferences.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "restaurant_id": {"type": "string", "description": "Restaurant ID (e.g. R001)"},
                "diet": {"type": "string"},
                "excluded_allergens": {"type": "array", "items": {"type": "string"}},
                "spice_level": {"type": "integer"},
                "min_spice_level": {"type": "integer"},
                "max_spice_level": {"type": "integer"},
                "max_price": {"type": "number"},
                "max_eta_minutes": {"type": "integer"}
            },
            "required": ["restaurant_id"]
        }
    },
    {
        "name": "add_to_cart",
        "description": "Add, set quantity, remove, replace, or clear cart items. Validates dish IDs, diet, allergens, and budget.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["add", "set_quantity", "remove", "replace", "clear"], "default": "add"},
                "dish_id": {"type": "string", "description": "Dish ID (e.g. D0001)"},
                "quantity": {"type": "integer", "default": 1},
                "replace_dish_id": {"type": "string", "description": "Dish ID to replace when action is replace"}
            }
        }
    },
    {
        "name": "view_cart",
        "description": "View current user's cart, items, subtotal, delivery fee, total, ETA, remaining budget, and safety status.",
        "inputSchema": {
            "type": "object",
            "properties": {}
        }
    },
    {
        "name": "preview_order",
        "description": "Generate order summary and cryptographically random single-use confirmation ID.",
        "inputSchema": {
            "type": "object",
            "properties": {}
        }
    },
    {
        "name": "place_order",
        "description": "Place food order using valid unexpired confirmation ID.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "confirmation_id": {"type": "string", "description": "Valid unexpired confirmation ID from preview_order"},
                "high_value_confirm": {"type": "boolean", "default": False, "description": "Required True for orders over ₹2,000"}
            },
            "required": ["confirmation_id"]
        }
    },
    {
        "name": "track_order",
        "description": "Track current order status, ETA, and progress history.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "Order ID (e.g. ORD-12345678)"}
            },
            "required": ["order_id"]
        }
    },
    {
        "name": "cancel_order",
        "description": "Cancel an eligible active order.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "Order ID to cancel"},
                "reason": {"type": "string", "description": "Reason for cancellation"}
            },
            "required": ["order_id"]
        }
    },
    {
        "name": "optimize_meal",
        "description": "Smart Meal Optimizer: generate optimal meal combinations for N people matching budget and dietary rules.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "num_people": {"type": "integer", "default": 1},
                "budget": {"type": "number"},
                "cuisine": {"type": "string"},
                "spice_preference": {"type": "integer"},
                "delivery_time": {"type": "integer"}
            }
        }
    },
    {
        "name": "suggest_alternatives",
        "description": "Auto-Recovery: suggest safe alternative options when exact match is unavailable.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "max_price": {"type": "number"},
                "max_eta": {"type": "integer"},
                "city": {"type": "string"},
                "cuisine": {"type": "string"},
                "diet": {"type": "string"},
                "excluded_allergens": {"type": "array", "items": {"type": "string"}},
                "min_spice_level": {"type": "integer"},
                "max_spice_level": {"type": "integer"}
            },
            "required": ["query"]
        }
    }
]

def execute_mcp_tool(tool_name: str, args: Dict[str, Any], user: User, db: Session) -> Dict[str, Any]:
    if tool_name == "search_restaurants":
        profile_budget = user.budget if user.budget is not None else 500.0
        requested_max_price = args.get("max_price")
        applied_max_price = max(0.0, profile_budget - 30.0)
        if requested_max_price is not None:
            applied_max_price = min(applied_max_price, requested_max_price)
        effective_allergens = normalize_allergen_list(
            list(user.allergens or []) + list(args.get("excluded_allergens") or [])
        )
        res = search_restaurants_and_dishes(
            user=user,
            db=db,
            query=args.get("query"),
            cuisine=args.get("cuisine"),
            city=args.get("city"),
            diet=args.get("diet"),
            excluded_allergens=args.get("excluded_allergens"),
            min_price=args.get("min_price"),
            max_price=args.get("max_price"),
            min_rating=args.get("min_rating"),
            max_eta_minutes=args.get("max_eta_minutes"),
            spice_level=args.get("spice_level"),
            min_spice_level=args.get("min_spice_level"),
            max_spice_level=args.get("max_spice_level"),
            limit=args.get("limit", 5)
        )
        return {
            "results": res,
            "count": len(res),
            "applied_constraints": {
                "city": args.get("city") or user.city or "Bengaluru",
                "cuisine": args.get("cuisine"),
                "diet": effective_diet(user.diet, args.get("diet")),
                "excluded_allergens": effective_allergens,
                "max_dish_price": applied_max_price,
                "min_price": args.get("min_price"),
                "min_rating": args.get("min_rating"),
                "max_eta_minutes": args.get("max_eta_minutes"),
                "spice_level": args.get("spice_level"),
                "min_spice_level": args.get("min_spice_level"),
                "max_spice_level": args.get("max_spice_level"),
            },
        }

    elif tool_name == "get_menu":
        res = get_restaurant_menu(
            restaurant_id=args.get("restaurant_id"),
            user=user,
            db=db,
            diet=args.get("diet"),
            excluded_allergens=args.get("excluded_allergens"),
            spice_level=args.get("spice_level"),
            max_spice_level=args.get("max_spice_level"),
            max_price=args.get("max_price"),
            min_spice_level=args.get("min_spice_level"),
            max_eta_minutes=args.get("max_eta_minutes"),
        )
        if not res:
            return {"error": f"Restaurant '{args.get('restaurant_id')}' not found."}
        return res

    elif tool_name == "add_to_cart":
        res, msg = modify_cart(
            user=user,
            action=args.get("action", "add"),
            dish_id=args.get("dish_id"),
            quantity=args.get("quantity", 1),
            replace_dish_id=args.get("replace_dish_id"),
            db=db,
            max_total_budget=args.get("max_total_budget"),
        )
        return {"cart": res.dict(), "message": msg}

    elif tool_name == "view_cart":
        cart = get_or_create_cart(user.id, db)
        res = format_cart_response(user, cart, db)
        return res.dict()

    elif tool_name == "preview_order":
        cart = get_or_create_cart(user.id, db)
        conf, msg = create_order_confirmation(
            user,
            cart,
            db,
            max_total_budget=args.get("max_total_budget"),
        )
        if not conf:
            return {"error": msg}

        restaurant = db.query(Restaurant).filter(Restaurant.id == cart.restaurant_id).first()
        cart_res = format_cart_response(user, cart, db)

        return {
            "confirmation_id": conf.id,
            "cart_id": cart.id,
            "cart_version": cart.version,
            "restaurant_id": cart.restaurant_id,
            "restaurant_name": restaurant.name if restaurant else "",
            "items": [i.dict() for i in cart_res.items],
            "subtotal": cart_res.subtotal,
            "delivery_fee": cart_res.delivery_fee,
            "total_amount": cart_res.total_amount,
            "delivery_address": user.delivery_address or "Default Address",
            "delivery_eta_minutes": cart_res.delivery_eta_minutes,
            "expires_at": conf.expires_at.isoformat(),
            "is_high_value": conf.is_high_value,
            "requires_high_value_confirmation": conf.is_high_value,
            "instruction": "Display this order preview to the user and wait for explicit confirmation before calling place_order."
        }

    elif tool_name == "place_order":
        order, msg = place_order(
            user=user,
            confirmation_id=args.get("confirmation_id"),
            high_value_confirm=args.get("high_value_confirm", False),
            db=db,
            max_total_budget=args.get("max_total_budget"),
        )
        if not order:
            return {"error": msg}

        return {
            "success": True,
            "order_id": order.id,
            "status": order.status,
            "total_amount": order.total_amount,
            "delivery_eta_minutes": order.delivery_eta_minutes,
            "message": "Order placed successfully!"
        }

    elif tool_name == "track_order":
        order, msg = track_order(user.id, args.get("order_id"), db)
        if not order:
            return {"error": msg}
        return {
            "order_id": order.id,
            "status": order.status,
            "delivery_eta_minutes": order.delivery_eta_minutes,
            "total_amount": order.total_amount,
            "status_history": [{"status": h.status, "timestamp": h.timestamp.isoformat()} for h in order.history]
        }

    elif tool_name == "cancel_order":
        ok, msg = cancel_order(user.id, args.get("order_id"), args.get("reason", "Cancelled"), db)
        if not ok:
            return {"error": msg}
        return {"success": True, "message": msg, "order_id": args.get("order_id")}

    elif tool_name == "optimize_meal":
        return optimize_meal(
            user=user,
            db=db,
            num_people=args.get("num_people", 1),
            budget=args.get("budget"),
            cuisine=args.get("cuisine"),
            spice_preference=args.get("spice_preference"),
            delivery_time=args.get("delivery_time")
        )

    elif tool_name == "suggest_alternatives":
        return suggest_alternatives(
            user=user,
            db=db,
            query=args.get("query"),
            requested_max_price=args.get("max_price"),
            requested_max_eta=args.get("max_eta"),
            city=args.get("city"),
            cuisine=args.get("cuisine"),
            diet=args.get("diet"),
            excluded_allergens=args.get("excluded_allergens"),
            min_spice_level=args.get("min_spice_level"),
            max_spice_level=args.get("max_spice_level"),
        )

    else:
        return {"error": f"Unknown tool '{tool_name}'"}
