import json
from typing import Any, Literal, Optional

from mcp.server.fastmcp import Context, FastMCP

from backend.database import SessionLocal
from backend.models.user import User
from backend.services.auth import get_current_user_from_token
from backend.mcp.tools import execute_mcp_tool


mcp = FastMCP(
    name="Twiggy Genie+ Remote MCP Server",
    stateless_http=True,
    json_response=True,
    streamable_http_path="/",
)


def _execute_tool(name: str, arguments: dict[str, Any], ctx: Context) -> dict[str, Any]:
    request = ctx.request_context.request
    user_id = request.scope.get("state", {}).get("mcp_user_id")
    if not user_id:
        raise PermissionError("Authenticated MCP user is unavailable.")

    with SessionLocal() as db:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise PermissionError("Authenticated MCP user no longer exists.")
        result = execute_mcp_tool(name, arguments, user, db)
        if "error" in result:
            raise ValueError(result["error"])
        if name == "add_to_cart" and result.get("message", "").startswith(
            ("Error:", "Safety restriction blocked", "Budget restriction blocked")
        ):
            raise ValueError(result["message"])
        return result


@mcp.tool(description="Search open restaurants and dishes while enforcing dietary and allergen restrictions.")
def search_restaurants(
    ctx: Context,
    query: Optional[str] = None,
    cuisine: Optional[str] = None,
    city: Optional[str] = None,
    diet: Optional[str] = None,
    excluded_allergens: Optional[list[str]] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    min_rating: Optional[float] = None,
    max_eta_minutes: Optional[int] = None,
    spice_level: Optional[int] = None,
    min_spice_level: Optional[int] = None,
    max_spice_level: Optional[int] = None,
    limit: int = 5,
) -> dict[str, Any]:
    return _execute_tool(
        "search_restaurants",
        {
            "query": query,
            "cuisine": cuisine,
            "city": city,
            "diet": diet,
            "excluded_allergens": excluded_allergens,
            "min_price": min_price,
            "max_price": max_price,
            "min_rating": min_rating,
            "max_eta_minutes": max_eta_minutes,
            "spice_level": spice_level,
            "min_spice_level": min_spice_level,
            "max_spice_level": max_spice_level,
            "limit": limit,
        },
        ctx,
    )


@mcp.tool(description="Retrieve a restaurant menu filtered by diet, allergens, spice, and price.")
def get_menu(
    restaurant_id: str,
    ctx: Context,
    diet: Optional[str] = None,
    excluded_allergens: Optional[list[str]] = None,
    spice_level: Optional[int] = None,
    min_spice_level: Optional[int] = None,
    max_spice_level: Optional[int] = None,
    max_price: Optional[float] = None,
    max_eta_minutes: Optional[int] = None,
) -> dict[str, Any]:
    return _execute_tool(
        "get_menu",
        {
            "restaurant_id": restaurant_id,
            "diet": diet,
            "excluded_allergens": excluded_allergens,
            "spice_level": spice_level,
            "min_spice_level": min_spice_level,
            "max_spice_level": max_spice_level,
            "max_price": max_price,
            "max_eta_minutes": max_eta_minutes,
        },
        ctx,
    )


@mcp.tool(description="Add, set, remove, replace, or clear validated cart items.")
def add_to_cart(
    ctx: Context,
    action: Literal["add", "set_quantity", "remove", "replace", "clear"] = "add",
    dish_id: Optional[str] = None,
    quantity: int = 1,
    replace_dish_id: Optional[str] = None,
    max_total_budget: Optional[float] = None,
) -> dict[str, Any]:
    return _execute_tool(
        "add_to_cart",
        {
            "action": action,
            "dish_id": dish_id,
            "quantity": quantity,
            "replace_dish_id": replace_dish_id,
            "max_total_budget": max_total_budget,
        },
        ctx,
    )


@mcp.tool(description="View the authenticated user's cart and its safety and budget status.")
def view_cart(ctx: Context) -> dict[str, Any]:
    return _execute_tool("view_cart", {}, ctx)


@mcp.tool(description="Create an order preview and a short-lived confirmation ID.")
def preview_order(
    ctx: Context,
    max_total_budget: Optional[float] = None,
) -> dict[str, Any]:
    return _execute_tool(
        "preview_order",
        {"max_total_budget": max_total_budget},
        ctx,
    )


@mcp.tool(description="Place an order using a valid, unexpired confirmation ID.")
def place_order(
    confirmation_id: str,
    ctx: Context,
    high_value_confirm: bool = False,
    max_total_budget: Optional[float] = None,
) -> dict[str, Any]:
    return _execute_tool(
        "place_order",
        {
            "confirmation_id": confirmation_id,
            "high_value_confirm": high_value_confirm,
            "max_total_budget": max_total_budget,
        },
        ctx,
    )


@mcp.tool(description="Track an order owned by the authenticated user.")
def track_order(order_id: str, ctx: Context) -> dict[str, Any]:
    return _execute_tool("track_order", {"order_id": order_id}, ctx)


@mcp.tool(description="Cancel an eligible order owned by the authenticated user.")
def cancel_order(
    order_id: str,
    ctx: Context,
    reason: str = "User requested cancellation",
) -> dict[str, Any]:
    return _execute_tool(
        "cancel_order",
        {"order_id": order_id, "reason": reason},
        ctx,
    )


@mcp.tool(description="Optimize a safe meal combination for a group and budget.")
def optimize_meal(
    ctx: Context,
    num_people: int = 1,
    budget: Optional[float] = None,
    cuisine: Optional[str] = None,
    spice_preference: Optional[int] = None,
    delivery_time: Optional[int] = None,
) -> dict[str, Any]:
    return _execute_tool(
        "optimize_meal",
        {
            "num_people": num_people,
            "budget": budget,
            "cuisine": cuisine,
            "spice_preference": spice_preference,
            "delivery_time": delivery_time,
        },
        ctx,
    )


@mcp.tool(description="Suggest safe alternatives when an exact restaurant or dish match is unavailable.")
def suggest_alternatives(
    query: str,
    ctx: Context,
    max_price: Optional[float] = None,
    max_eta: Optional[int] = None,
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    diet: Optional[str] = None,
    excluded_allergens: Optional[list[str]] = None,
    min_spice_level: Optional[int] = None,
    max_spice_level: Optional[int] = None,
) -> dict[str, Any]:
    return _execute_tool(
        "suggest_alternatives",
        {
            "query": query,
            "max_price": max_price,
            "max_eta": max_eta,
            "city": city,
            "cuisine": cuisine,
            "diet": diet,
            "excluded_allergens": excluded_allergens,
            "min_spice_level": min_spice_level,
            "max_spice_level": max_spice_level,
        },
        ctx,
    )


class BearerAuthMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        authorization = headers.get(b"authorization", b"").decode("latin-1")
        scheme, _, token = authorization.partition(" ")
        user = None
        if scheme.lower() == "bearer" and token.strip():
            with SessionLocal() as db:
                user = get_current_user_from_token(token.strip(), db)

        if not user:
            body = json.dumps({"detail": "Valid Bearer token required."}).encode()
            await send(
                {
                    "type": "http.response.start",
                    "status": 401,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode()),
                        (b"www-authenticate", b"Bearer"),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": body})
            return

        scope.setdefault("state", {})["mcp_user_id"] = user.id
        await self.app(scope, receive, send)


mcp_app = BearerAuthMiddleware(mcp.streamable_http_app())
