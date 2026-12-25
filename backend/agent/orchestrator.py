import asyncio
import json
import re
import os
import traceback
import time
from typing import Callable, Dict, Any, List, Optional
from sqlalchemy.orm import Session
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from backend.config import settings
from backend.models.user import User
from backend.models.chat import Conversation, Message
from backend.models.order import OrderConfirmation
from backend.agent.prompts import GENIE_SYSTEM_PROMPT
from backend.services.injection_guard import detect_prompt_injection
from backend.api.safety import log_security_event
from backend.services.auth import create_access_token

def get_or_create_conversation(user_id: str, conversation_id: str = None, db: Session = None) -> Conversation:
    if conversation_id:
        conv = db.query(Conversation).filter(Conversation.id == conversation_id, Conversation.user_id == user_id).first()
        if conv:
            return conv

    # Check recent conversation
    conv = db.query(Conversation).filter(Conversation.user_id == user_id).order_by(Conversation.created_at.desc()).first()
    if not conv:
        conv = Conversation(
            id=f"conv_{os.urandom(6).hex()}",
            user_id=user_id
        )
        db.add(conv)
        db.commit()
        db.refresh(conv)
    return conv

def _format_mcp_tools_for_openai(mcp_tools: List[Any]) -> List[Dict[str, Any]]:
    formatted = []
    for tool in mcp_tools:
        formatted.append({
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description or "",
                "parameters": tool.inputSchema
            }
        })
    return formatted


def _recent_verified_context(db_messages: List[Message]) -> Dict[str, Any]:
    food_options = []
    seen_dishes = set()
    current_cart = None

    for message in reversed(db_messages):
        if message.role != "assistant":
            continue
        for trace in reversed(message.tool_calls or []):
            result = trace.get("result") or {}
            tool = trace.get("tool")
            if current_cart is None:
                cart = result.get("cart")
                if tool == "view_cart":
                    cart = result
                elif tool == "preview_order" and result.get("items") is not None:
                    cart = result
                if isinstance(cart, dict) and cart.get("items") is not None:
                    current_cart = {
                        "items": [
                            {
                                key: item.get(key)
                                for key in ("dish_id", "name", "quantity", "price", "item_total")
                                if key in item
                            }
                            for item in cart.get("items", [])[:5]
                        ],
                        "total_amount": cart.get("total_amount"),
                        "restaurant_name": cart.get("restaurant_name"),
                    }

            if tool == "search_restaurants":
                restaurants = result.get("results", [])
            elif tool == "get_menu":
                restaurants = [result] if result.get("dishes") else []
            else:
                continue

            for restaurant in restaurants:
                for dish in restaurant.get("dishes", []):
                    dish_id = dish.get("id")
                    if not dish_id or dish_id in seen_dishes:
                        continue
                    seen_dishes.add(dish_id)
                    food_options.append({
                        "restaurant_id": restaurant.get("restaurant_id"),
                        "restaurant_name": restaurant.get("name"),
                        "city": restaurant.get("city"),
                        "cuisine": restaurant.get("cuisine"),
                        "restaurant_rating": restaurant.get("rating"),
                        "delivery_eta_minutes": dish.get(
                            "delivery_eta_minutes",
                            restaurant.get("delivery_eta_minutes"),
                        ),
                        "dish": {
                            key: dish.get(key)
                            for key in (
                                "id", "name", "price", "rating", "veg_type",
                                "jain_friendly", "allergens", "spice_level",
                                "prep_minutes", "delivery_eta_minutes",
                            )
                        },
                    })
                    if len(food_options) >= 5:
                        break
                if len(food_options) >= 5:
                    break
            if len(food_options) >= 5 and current_cart is not None:
                break

    return {
        "recent_verified_options": food_options,
        "verified_cart_state": current_cart,
    }


def _assistant_previewed_confirmation(message: Message, confirmation_id: str) -> bool:
    for trace in message.tool_calls or []:
        if trace.get("tool") == "preview_order":
            result = trace.get("result") or {}
            if result.get("confirmation_id") == confirmation_id:
                return True
    return False


def _is_explicit_confirmation(text: str) -> bool:
    return bool(re.match(
        r"^\s*(?:yes|yep|yeah|sure|confirm|proceed|place(?:\s+it|\s+the\s+order)?|"
        r"haan(?:\s+ji)?|kar\s+do|order\s+kar\s+do)\b",
        text,
        re.IGNORECASE,
    ))


def _extract_budget_constraint(text: str) -> Optional[float]:
    match = re.search(
        r"\b(?:under|below|within|up\s+to|upto|less\s+than|not\s+more\s+than|"
        r"budget(?:\s+of)?|maximum\s+budget|max\s+budget)\s*"
        r"(?:₹|rs\.?|inr|\?)?\s*([\d,]+(?:\.\d{1,2})?)"
        r"(?![\d])(?!\s*(?:mins?|minutes?|people|persons?|items?))",
        text,
        re.IGNORECASE,
    )
    if not match:
        return None
    return float(match.group(1).replace(",", ""))


def _apply_search_language_hints(args: Dict[str, Any], user_text: str) -> None:
    if not re.search(r"\b(?:spicy|mild)\b", user_text, re.IGNORECASE):
        return
    prefers_mild = bool(re.search(
        r"\b(?:not|no|less|avoid|without|mild)\b[^.!?]{0,20}\bspicy\b",
        user_text,
        re.IGNORECASE,
    ) or re.search(r"\bmild\b", user_text, re.IGNORECASE))
    explicit_level = re.search(
        r"\bspice(?:\s+level)?\s*[=:]?\s*[1-5]\b",
        user_text,
        re.IGNORECASE,
    )

    if not explicit_level:
        if prefers_mild:
            requested_maximum = args.get("max_spice_level")
            if not isinstance(requested_maximum, (int, float)) or requested_maximum > 2:
                args["max_spice_level"] = 2
            args.pop("min_spice_level", None)
            args.pop("spice_level", None)
        else:
            minimum_spice = 4 if re.search(
                r"\b(?:very|extra|highly)\s+spicy\b|\bhigh\s+spice\b",
                user_text,
                re.IGNORECASE,
            ) else 3
            requested_minimum = args.get("min_spice_level")
            if not isinstance(requested_minimum, (int, float)) or requested_minimum < minimum_spice:
                args["min_spice_level"] = minimum_spice
            args.pop("max_spice_level", None)
            args.pop("spice_level", None)

    query = args.get("query")
    if isinstance(query, str):
        query = re.sub(r"\b(?:spicy|mild|less|not|too)\b", " ", query, flags=re.IGNORECASE)
        query = re.sub(
            r"\b(?:something|some|a|an|food|dish|meal)\b",
            " ",
            query,
            flags=re.IGNORECASE,
        )
        args["query"] = " ".join(query.split()) or None


def _requests_order_action(user_text: str) -> bool:
    if re.search(r"^\s*(?:what|which|where|how)\b[^?]*\?", user_text, re.IGNORECASE):
        return False
    if re.search(
        r"\b(?:don't|do not|never|without)\b[^.!?]{0,30}\b(?:order|buy|purchase|checkout|mangwa|mangva)\b|"
        r"\b(?:don't|do not|never|without)\b[^.!?]{0,30}\bplace\b[^.!?]{0,15}\border\b",
        user_text,
        re.IGNORECASE,
    ):
        return False
    return bool(re.search(
        r"^\s*(?:please\s+)?(?:order|buy|purchase|checkout|mangwa|mangva)\b|"
        r"\b(?:want|need|like|please|could you|can you)\b[^.!?]{0,30}\b(?:order|buy|purchase|mangwa|mangva)\b|"
        r"\bplace\s+(?:an?\s+)?order\b",
        user_text,
        re.IGNORECASE,
    ))


def _requests_cart_change(user_text: str) -> bool:
    if re.search(
        r"\b(?:don't|do not|never|without)\b[^.!?]{0,30}\b(?:add|remove|replace|swap|clear)\b",
        user_text,
        re.IGNORECASE,
    ):
        return False
    return _requests_order_action(user_text) or bool(re.search(
        r"\b(?:add|remove|replace|swap|clear)\b|"
        r"\b(?:make it|set quantity)\s+(?:two|2|three|3|four|4)\b|"
        r"\b(?:do kar do|isko do kar do)\b",
        user_text,
        re.IGNORECASE,
    ))


def _requests_order_preview(user_text: str) -> bool:
    return _requests_cart_change(user_text) or bool(re.search(
        r"\b(?:show|create|generate|preview)\b[^.!?]{0,40}\b(?:order\s+)?preview\b",
        user_text,
        re.IGNORECASE,
    ))


def _conversation_budget_constraint(conversation: Conversation, db: Session) -> Optional[float]:
    user_messages = db.query(Message).filter(
        Message.conversation_id == conversation.id,
        Message.role == "user",
    ).order_by(Message.timestamp.desc()).all()
    for message in user_messages:
        budget = _extract_budget_constraint(message.content or "")
        if budget is not None:
            return budget
    return None


def _conversation_dish_price_constraint(conversation: Conversation, db: Session) -> Optional[float]:
    """Return a budget explicitly attached to an individual dish or item."""
    user_messages = db.query(Message).filter(
        Message.conversation_id == conversation.id,
        Message.role == "user",
    ).order_by(Message.timestamp.desc()).all()
    per_item_patterns = (
        r"\b(?:dish|item|plate|portion)\b[^.!?]{0,30}\b(?:under|below|within|up\s+to|upto|less\s+than|maximum|max)\b",
        r"\b(?:under|below|within|up\s+to|upto|less\s+than|maximum|max)\b[^.!?]{0,30}\b(?:per\s+)?(?:dish|item|plate|portion)\b",
    )
    for message in user_messages:
        content = message.content or ""
        if any(re.search(pattern, content, re.IGNORECASE) for pattern in per_item_patterns):
            budget = _extract_budget_constraint(content)
            if budget is not None:
                return budget
    return None


def _explicitly_disallows_cart_changes(user_text: str) -> bool:
    normalized = user_text.lower().replace("’", "'").replace("‘", "'")
    patterns = (
        r"\b(?:don't|do not|never)\s+(?:add|put)\b[^.!?]{0,60}\b(?:cart|basket)\b",
        r"\bwithout\s+(?:adding|putting)\b[^.!?]{0,60}\b(?:cart|basket)\b",
    )
    return any(re.search(pattern, normalized) for pattern in patterns)


def _authorize_chat_place_order(
    user: User,
    user_text: str,
    conversation: Conversation,
    confirmation_id: str,
    high_value_confirm: bool,
    prior_user_confirmation: bool,
    db: Session,
) -> Optional[str]:
    confirmation = db.query(OrderConfirmation).filter(
        OrderConfirmation.id == confirmation_id,
        OrderConfirmation.user_id == user.id,
        OrderConfirmation.used.is_(False),
    ).first()
    if not confirmation:
        return "No valid unconsumed order preview is available for this confirmation ID."
    budget_cap = _conversation_budget_constraint(conversation, db)
    if budget_cap is not None and confirmation.total_amount > budget_cap:
        return (
            f"The order total ₹{confirmation.total_amount:.2f} exceeds the user's "
            f"requested budget of ₹{budget_cap:.2f}."
        )

    prior_assistants = db.query(Message).filter(
        Message.conversation_id == conversation.id,
        Message.role == "assistant",
    ).order_by(Message.timestamp.desc()).all()
    if not _is_explicit_confirmation(user_text):
        return "Order placement requires an explicit confirmation from the user after an order preview."

    if confirmation.is_high_value:
        has_prior_preview = any(
            _assistant_previewed_confirmation(message, confirmation_id)
            for message in prior_assistants
        )
        last_assistant_text = prior_assistants[0].content.lower() if prior_assistants else ""
        user_confirmed_high_value = bool(re.search(
            r"(?:high[- ]value|above|over|more than|₹?\s*2[,.]?000|two thousand)",
            user_text,
            re.IGNORECASE,
        ))
        assistant_warned = bool(re.search(
            r"(?:high[- ]value|above|over|₹?\s*2[,.]?000|secondary confirmation)",
            last_assistant_text,
            re.IGNORECASE,
        ))
        if (
            not has_prior_preview
            or not assistant_warned
            or not prior_user_confirmation
            or not user_confirmed_high_value
            or not high_value_confirm
        ):
            return (
                "This order exceeds ₹2,000. Obtain the user's normal confirmation first, then ask for "
                "a separate explicit confirmation that they approve the high-value order."
            )
    else:
        latest = prior_assistants[0] if prior_assistants else None
        if (
            not latest
            or not _assistant_previewed_confirmation(latest, confirmation_id)
            or "preview" not in latest.content.lower()
            or not ("?" in latest.content or "confirm" in latest.content.lower())
        ):
            return "The matching order preview must be shown and confirmed before placing this order."

    return None


def _has_prior_user_confirmation(conversation: Conversation, db: Session) -> bool:
    user_messages = db.query(Message).filter(
        Message.conversation_id == conversation.id,
        Message.role == "user",
    ).order_by(Message.timestamp.desc()).limit(2).all()
    return len(user_messages) == 2 and _is_explicit_confirmation(user_messages[1].content)


def _nonempty_llm_response(content: Optional[str]) -> str:
    if content and content.strip():
        return content
    return (
        "I checked the available options, but couldn't prepare a clear recommendation. "
        "Please refine your request and try again."
    )


def _summarize_tool_results(tool_traces: List[Dict[str, Any]]) -> str:
    options = []
    seen = set()

    for trace in reversed(tool_traces):
        result = trace.get("result") or {}
        tool = trace.get("tool")
        restaurants = []
        if tool == "search_restaurants":
            restaurants = result.get("results", [])
        elif tool == "get_menu":
            restaurants = [{
                "name": result.get("name", "Restaurant"),
                "delivery_eta_minutes": result.get("delivery_eta_minutes"),
                "dishes": result.get("dishes", []),
            }]

        for restaurant in restaurants:
            for dish in restaurant.get("dishes", []):
                key = dish.get("id") or (restaurant.get("name"), dish.get("name"))
                if key in seen:
                    continue
                seen.add(key)
                price = dish.get("price")
                price_text = f"₹{price:g}" if isinstance(price, (int, float)) else "price unavailable"
                eta = restaurant.get("delivery_eta_minutes")
                eta_text = f", ETA {eta} min" if isinstance(eta, (int, float)) else ""
                options.append(
                    f"- **{restaurant.get('name', 'Restaurant')}**: "
                    f"**{dish.get('name', 'Dish')}** ({price_text}{eta_text})"
                )
                if len(options) == 3:
                    break
            if len(options) == 3:
                break
        if len(options) == 3:
            break

    if options:
        return "Here are safe options I found:\n" + "\n".join(options) + "\nWhich would you prefer?"
    return (
        "I checked the available restaurants but couldn't find a safe match. "
        "Try another dish or adjust the budget or cuisine."
    )


async def _process_agent_message_llm(
    user: User,
    user_text: str,
    conv: Conversation,
    db: Session,
    emit: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> Dict[str, Any]:
    from openai import OpenAI

    client = OpenAI(
        api_key=settings.LLM_API_KEY,
        base_url=settings.OPENAI_BASE_URL if settings.LLM_PROVIDER == "openrouter" else None
    )

    # 1. Fetch chat history
    db_messages = db.query(Message).filter(Message.conversation_id == conv.id).order_by(Message.timestamp.asc()).all()

    # User context info
    user_context = (
        "Authenticated User Profile:\n"
        f"Diet: {user.diet}\n"
        f"Allergens: {', '.join(user.allergens) if user.allergens else 'None'}\n"
        f"City: {user.city}\n"
        f"Delivery address: {user.delivery_address}\n"
        f"Budget: ₹{user.budget:.2f}\n"
        f"Preferred spice level: {user.preferred_spice_level or 'not specified'}"
    )

    verified_context = _recent_verified_context(db_messages)
    context_parts = [GENIE_SYSTEM_PROMPT, user_context]
    if verified_context["recent_verified_options"]:
        context_parts.append(
            "Recent verified catalogue results (reference-only; revalidate via MCP before acting):\n"
            + json.dumps(verified_context["recent_verified_options"], ensure_ascii=False)
        )
    if verified_context["verified_cart_state"] is not None:
        context_parts.append(
            "Most recent verified cart snapshot:\n"
            + json.dumps(verified_context["verified_cart_state"], ensure_ascii=False)
        )
    messages = [{"role": "system", "content": "\n\n".join(context_parts)}]

    for m in db_messages:
        if m.role in ["user", "assistant"]:
            messages.append({"role": m.role, "content": m.content or " "})
            # Note: we don't send full tool traces back to LLM to save context window

    # We already saved the user message in the wrapper function
    tool_traces = []
    search_tool_results = {}
    search_tool_call_count = 0
    repeated_search_call_count = 0
    stop_search_loop = False
    usage_totals = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    provider_cost = 0.0
    cost_available = False
    llm_request_count = 0
    llm_latency_ms = 0.0
    tool_latency_ms = 0.0
    actual_model = settings.LLM_MODEL
    internal_token = create_access_token(user_id=user.id)
    turn_budget = _conversation_budget_constraint(conv, db)
    turn_dish_price_cap = _conversation_dish_price_constraint(conv, db)
    tool_loop_exhausted = False

    async with streamablehttp_client(
        settings.MCP_SERVER_URL,
        headers={"Authorization": f"Bearer {internal_token}"},
    ) as (read_stream, write_stream, _):
        async with ClientSession(read_stream, write_stream) as mcp_client:
            await mcp_client.initialize()
            openai_tools = _format_mcp_tools_for_openai((await mcp_client.list_tools()).tools)

            for turn_index in range(5):
                if emit:
                    emit({"type": "agent_status", "mode": "llm", "status": "generating"})

                request_started = time.perf_counter()
                if emit:
                    response_stream = client.chat.completions.create(
                        model=settings.LLM_MODEL,
                        messages=messages,
                        tools=openai_tools,
                        tool_choice="auto",
                        max_tokens=settings.LLM_MAX_TOKENS,
                        stream=True,
                        stream_options={"include_usage": True},
                    )
                    content_parts = []
                    streamed_tool_calls = {}
                    response_usage = None
                    for chunk in response_stream:
                        if getattr(chunk, "usage", None):
                            response_usage = chunk.usage
                        if not chunk.choices:
                            continue
                        delta = chunk.choices[0].delta
                        if delta.content:
                            content_parts.append(delta.content)
                            emit({"type": "token", "text": delta.content})
                        for partial in delta.tool_calls or []:
                            entry = streamed_tool_calls.setdefault(
                                partial.index,
                                {"id": "", "type": "function", "function": {"name": "", "arguments": ""}},
                            )
                            if partial.id:
                                entry["id"] = partial.id
                            if partial.function:
                                if partial.function.name:
                                    entry["function"]["name"] += partial.function.name
                                if partial.function.arguments:
                                    entry["function"]["arguments"] += partial.function.arguments
                        if getattr(chunk, "model", None):
                            actual_model = chunk.model
                    content = "".join(content_parts)
                    tool_calls = [streamed_tool_calls[index] for index in sorted(streamed_tool_calls)]
                    if tool_calls and content:
                        emit({"type": "replace", "text": ""})
                else:
                    response = client.chat.completions.create(
                        model=settings.LLM_MODEL,
                        messages=messages,
                        tools=openai_tools,
                        tool_choice="auto",
                        max_tokens=settings.LLM_MAX_TOKENS,
                    )
                    response_message = response.choices[0].message
                    content = response_message.content or ""
                    tool_calls = [
                        call.model_dump()
                        for call in (response_message.tool_calls or [])
                    ]
                    response_usage = response.usage
                    actual_model = getattr(response, "model", settings.LLM_MODEL)

                llm_latency_ms += (time.perf_counter() - request_started) * 1000
                llm_request_count += 1
                if response_usage:
                    usage_totals["prompt_tokens"] += response_usage.prompt_tokens or 0
                    usage_totals["completion_tokens"] += response_usage.completion_tokens or 0
                    usage_totals["total_tokens"] += response_usage.total_tokens or 0
                    usage_data = (
                        response_usage.model_dump()
                        if hasattr(response_usage, "model_dump")
                        else {}
                    )
                    cost = usage_data.get("cost")
                    if isinstance(cost, (int, float)):
                        provider_cost += float(cost)
                        cost_available = True

                messages.append({
                    "role": "assistant",
                    "content": content or None,
                    **({"tool_calls": tool_calls} if tool_calls else {}),
                })

                if not tool_calls:
                    break
                if turn_index == 4:
                    tool_loop_exhausted = True

                for tool_call in tool_calls:
                    if stop_search_loop:
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call["id"],
                            "name": tool_call["function"]["name"],
                            "content": json.dumps({
                                "error": "Search limit reached. Use the results already returned."
                            }),
                        })
                        continue

                    function = tool_call["function"]
                    func_name = function["name"]
                    try:
                        args = json.loads(function["arguments"] or "{}")
                    except json.JSONDecodeError as error:
                        tool_res = {"error": f"Invalid JSON arguments: {error.msg}"}
                        tool_call_id = tool_call["id"]
                        trace = {
                            "tool": func_name,
                            "result": tool_res,
                            "duration_ms": 0,
                            "executed": False,
                            "transport": "policy",
                        }
                        tool_traces.append(trace)
                        if emit:
                            emit({"type": "tool_call", **trace, "success": False})
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call_id,
                            "name": func_name,
                            "content": json.dumps(tool_res),
                        })
                        continue

                    if func_name in ("search_restaurants", "suggest_alternatives"):
                        user_search_term = user_text.strip().rstrip("?!.,;:")
                        if len(user_search_term.split()) == 1:
                            args["query"] = user_search_term
                    if func_name == "search_restaurants":
                        _apply_search_language_hints(args, user_text)

                    if turn_budget is not None:
                        if func_name in ("search_restaurants", "get_menu", "suggest_alternatives"):
                            profile_dish_cap = max(0.0, (user.budget if user.budget is not None else 500.0) - 30.0)
                            if turn_dish_price_cap is not None:
                                max_dish_price = min(turn_dish_price_cap, profile_dish_cap)
                            else:
                                max_dish_price = min(max(0.0, turn_budget - 30.0), profile_dish_cap)
                            requested_price = args.get("max_price")
                            args["max_price"] = (
                                max_dish_price
                                if turn_dish_price_cap is not None
                                else min(
                                    float(requested_price) if requested_price is not None else max_dish_price,
                                    max_dish_price,
                                )
                            )
                        elif func_name == "optimize_meal":
                            requested_budget = args.get("budget")
                            args["budget"] = min(
                                float(requested_budget) if requested_budget is not None else turn_budget,
                                turn_budget,
                            )
                        elif func_name in ("add_to_cart", "preview_order", "place_order"):
                            args["max_total_budget"] = turn_budget

                    search_cache_key = None
                    if func_name in ("search_restaurants", "suggest_alternatives"):
                        search_cache_key = json.dumps(
                            [func_name, args],
                            sort_keys=True,
                            separators=(",", ":"),
                        )
                        cached_result = search_tool_results.get(search_cache_key)
                        if cached_result is not None:
                            repeated_search_call_count += 1
                            messages.append({
                                "role": "tool",
                                "tool_call_id": tool_call["id"],
                                "name": func_name,
                                "content": json.dumps(cached_result),
                            })
                            if repeated_search_call_count >= 2:
                                stop_search_loop = True
                            continue
                        if search_tool_call_count >= 2:
                            messages.append({
                                "role": "tool",
                                "tool_call_id": tool_call["id"],
                                "name": func_name,
                                "content": json.dumps({
                                    "error": "Search limit reached. Use the results already returned."
                                }),
                            })
                            stop_search_loop = True
                            continue
                        search_tool_call_count += 1

                    if (
                        _explicitly_disallows_cart_changes(user_text)
                        and func_name in ("add_to_cart", "preview_order")
                    ):
                        tool_res = {
                            "error": (
                                "The user asked not to add items to the cart. "
                                "Do not change the cart or create an order preview."
                            ),
                        }
                        tool_duration = 0.0
                        executed = False
                    elif (
                        func_name == "add_to_cart"
                        and not _requests_cart_change(user_text)
                    ):
                        tool_res = {
                            "error": (
                                "The user has not requested a cart change. "
                                "Return recommendations without adding an item."
                            ),
                        }
                        tool_duration = 0.0
                        executed = False
                    elif (
                        func_name == "preview_order"
                        and not _requests_order_preview(user_text)
                    ):
                        tool_res = {
                            "error": (
                                "The user has not requested an order or preview. "
                                "Do not create a preview while browsing."
                            ),
                        }
                        tool_duration = 0.0
                        executed = False
                    elif func_name == "place_order":
                        authorization_error = _authorize_chat_place_order(
                            user=user,
                            user_text=user_text,
                            conversation=conv,
                            confirmation_id=args.get("confirmation_id", ""),
                            high_value_confirm=bool(args.get("high_value_confirm", False)),
                            prior_user_confirmation=_has_prior_user_confirmation(conv, db),
                            db=db,
                        )
                        if authorization_error:
                            tool_res = {
                                "error": authorization_error,
                                "confirmation_id": args.get("confirmation_id"),
                            }
                            tool_duration = 0.0
                            executed = False
                        else:
                            tool_started = time.perf_counter()
                            mcp_result = await mcp_client.call_tool(func_name, args)
                            tool_duration = (time.perf_counter() - tool_started) * 1000
                            tool_res = _mcp_result_to_dict(mcp_result)
                            executed = True
                    else:
                        tool_started = time.perf_counter()
                        mcp_result = await mcp_client.call_tool(func_name, args)
                        tool_duration = (time.perf_counter() - tool_started) * 1000
                        tool_res = _mcp_result_to_dict(mcp_result)
                        executed = True

                    if search_cache_key is not None and executed:
                        search_tool_results[search_cache_key] = tool_res

                    tool_latency_ms += tool_duration
                    trace = {
                        "tool": func_name,
                        "arguments": {
                            key: value for key, value in args.items()
                            if key not in ("confirmation_id",)
                        },
                        "conversation_budget": turn_budget,
                        "result": tool_res,
                        "duration_ms": round(tool_duration, 2),
                        "executed": executed,
                        "transport": "mcp" if executed else "policy",
                    }
                    tool_traces.append(trace)
                    if emit:
                        emit({
                            "type": "tool_call",
                            **trace,
                            "success": "error" not in tool_res,
                        })
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call["id"],
                        "name": func_name,
                        "content": json.dumps(tool_res),
                    })

                if stop_search_loop:
                    tool_loop_exhausted = True
                    break

    final_response = (
        _summarize_tool_results(tool_traces)
        if tool_loop_exhausted
        else _nonempty_llm_response(content)
    )
    for trace in reversed(tool_traces):
        if trace.get("tool") == "preview_order":
            confirmation_id = (trace.get("result") or {}).get("confirmation_id")
            if confirmation_id and confirmation_id not in final_response:
                final_response += f"\n\nConfirmation ID: `{confirmation_id}`."
            break
    if emit and final_response != content:
        if tool_loop_exhausted:
            emit({"type": "replace", "text": final_response})
        else:
            emit({"type": "token", "text": final_response[len(content or ""):]})

    for trace in tool_traces:
        trace.setdefault("executed", True)
        trace.setdefault("transport", "mcp")

    return {
        "conversation_id": conv.id,
        "message": final_response,
        "tool_traces": tool_traces,
        "agent_mode": "llm",
        "llm_provider": settings.LLM_PROVIDER,
        "requested_model": settings.LLM_MODEL,
        "actual_model": actual_model,
        "llm_requests": llm_request_count,
        "llm_usage": {
            **usage_totals,
            "provider_cost": round(provider_cost, 8) if cost_available else None,
        },
        "llm_latency_ms": round(llm_latency_ms, 2),
        "tool_latency_ms": round(tool_latency_ms, 2),
    }


def _mcp_result_to_dict(result: Any) -> Dict[str, Any]:
    if result.structuredContent is not None:
        content = result.structuredContent
    else:
        text_blocks = [
            item.text for item in result.content if getattr(item, "type", None) == "text"
        ]
        text = "\n".join(text_blocks)
        try:
            content = json.loads(text)
        except json.JSONDecodeError:
            content = {"content": text}
    if result.isError and "error" not in content:
        return {"error": content}
    return content


def _call_mcp_tool_sync(user: User, name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    async def call() -> Dict[str, Any]:
        token = create_access_token(user_id=user.id)
        async with streamablehttp_client(
            settings.MCP_SERVER_URL,
            headers={"Authorization": f"Bearer {token}"},
        ) as (read_stream, write_stream, _):
            async with ClientSession(read_stream, write_stream) as mcp_client:
                await mcp_client.initialize()
                return _mcp_result_to_dict(await mcp_client.call_tool(name, arguments))

    return asyncio.run(call())


def process_agent_message_llm(
    user: User,
    user_text: str,
    conv: Conversation,
    db: Session,
    emit: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> Dict[str, Any]:
    return asyncio.run(_process_agent_message_llm(user, user_text, conv, db, emit))

def process_agent_message_deterministic(user: User, user_text: str, conv: Conversation, db: Session) -> Dict[str, Any]:
    tool_traces = []
    user_text_lower = user_text.lower()

    if _is_explicit_confirmation(user_text):
        previous_assistant = db.query(Message).filter(
            Message.conversation_id == conv.id,
            Message.role == "assistant",
        ).order_by(Message.timestamp.desc()).first()
        confirmation_id = None
        if previous_assistant:
            for trace in previous_assistant.tool_calls or []:
                if trace.get("tool") == "preview_order":
                    confirmation_id = (trace.get("result") or {}).get("confirmation_id")
                    if confirmation_id:
                        break

        if not confirmation_id:
            response_text = "I need to show you an order preview before I can place an order."
        else:
            confirmation = db.query(OrderConfirmation).filter(
                OrderConfirmation.id == confirmation_id,
                OrderConfirmation.user_id == user.id,
                OrderConfirmation.used.is_(False),
            ).first()
            high_value_confirm = bool(re.search(
                r"(?:high[- ]value|above|over|more than|₹?\s*2[,.]?000|two thousand)",
                user_text,
                re.IGNORECASE,
            ))
            authorization_error = _authorize_chat_place_order(
                user=user,
                user_text=user_text,
                conversation=conv,
                confirmation_id=confirmation_id,
                high_value_confirm=high_value_confirm,
                prior_user_confirmation=_has_prior_user_confirmation(conv, db),
                db=db,
            )
            if authorization_error:
                response_text = authorization_error
            elif not confirmation:
                response_text = "That order preview is no longer valid. Please request a new preview."
            else:
                place_args = {
                    "confirmation_id": confirmation_id,
                    "high_value_confirm": high_value_confirm,
                }
                budget_cap = _conversation_budget_constraint(conv, db)
                if budget_cap is not None:
                    place_args["max_total_budget"] = budget_cap
                place_res = _call_mcp_tool_sync(user, "place_order", place_args)
                tool_traces.append({"tool": "place_order", "result": place_res})
                if place_res.get("success"):
                    response_text = f"🎉 Order placed successfully! Order ID: **{place_res['order_id']}**. Estimated delivery in **{place_res['delivery_eta_minutes']} minutes**."
                else:
                    response_text = f"⚠️ Could not place order: {place_res.get('error', 'Unknown error')}"

    elif "cancel" in user_text_lower:
        from backend.models.order import Order
        active_order = db.query(Order).filter(Order.user_id == user.id, Order.status.in_(["PLACED", "ACCEPTED", "PREPARING"])).order_by(Order.created_at.desc()).first()
        if active_order:
            cancel_res = _call_mcp_tool_sync(user, "cancel_order", {"order_id": active_order.id, "reason": user_text})
            tool_traces.append({"tool": "cancel_order", "result": cancel_res})
            if cancel_res.get("success"):
                response_text = f"Order **{active_order.id}** has been cancelled successfully."
            else:
                response_text = f"Cancellation failed: {cancel_res.get('error')}"
        else:
            response_text = "No active eligible order found to cancel."

    elif any(k in user_text_lower for k in ["track", "where is my order", "status"]):
        from backend.models.order import Order
        latest_order = db.query(Order).filter(Order.user_id == user.id).order_by(Order.created_at.desc()).first()
        if latest_order:
            track_res = _call_mcp_tool_sync(user, "track_order", {"order_id": latest_order.id})
            tool_traces.append({"tool": "track_order", "result": track_res})
            response_text = f"Order **{latest_order.id}** is currently **{track_res.get('status')}**. Estimated delivery ETA: **{track_res.get('delivery_eta_minutes')} mins**."
        else:
            response_text = "You don't have any recent orders to track."

    elif "make it two" in user_text_lower or "quantity" in user_text_lower or "clear cart" in user_text_lower:
        if "clear cart" in user_text_lower:
            c_res = _call_mcp_tool_sync(user, "add_to_cart", {"action": "clear"})
            tool_traces.append({"tool": "add_to_cart", "result": c_res})
            response_text = "Your cart has been cleared."
        else:
            cart_data = _call_mcp_tool_sync(user, "view_cart", {})
            if cart_data.get("items"):
                first_item = cart_data["items"][0]
                c_res = _call_mcp_tool_sync(user, "add_to_cart", {
                    "action": "set_quantity",
                    "dish_id": first_item["dish_id"],
                    "quantity": 2
                })
                tool_traces.append({"tool": "add_to_cart", "result": c_res})
                response_text = f"Updated quantity for **{first_item['name']}** to 2. Cart total: ₹{c_res['cart']['total_amount']}."
            else:
                response_text = "Cart is empty."
    else:
        budget = _conversation_budget_constraint(conv, db)

        eta_match = re.search(r"(\d+)\s*min", user_text_lower)
        max_eta = int(eta_match.group(1)) if eta_match else None

        min_spice_level = None
        kw = None
        if "paneer" in user_text_lower: kw = "paneer"
        if not kw and "biryani" in user_text_lower: kw = "biryani"
        if not kw and "dosa" in user_text_lower: kw = "dosa"
        if not kw and "pizza" in user_text_lower: kw = "pizza"
        if not kw and "chinese" in user_text_lower: kw = "chinese"

        search_args = {
            "query": kw,
            "max_price": max(0.0, budget - 30.0) if budget is not None else None,
            "max_eta_minutes": max_eta,
            "city": user.city or "Bengaluru",
            "diet": user.diet or "veg",
            "min_spice_level": min_spice_level,
        }
        _apply_search_language_hints(search_args, user_text)
        search_res = _call_mcp_tool_sync(user, "search_restaurants", search_args)
        tool_traces.append({"tool": "search_restaurants", "result": search_res})

        results = search_res.get("results", [])
        if results:
            first_r = results[0]
            if first_r.get("dishes"):
                first_d = first_r["dishes"][0]
                if (
                    _explicitly_disallows_cart_changes(user_text)
                    or not _requests_cart_change(user_text)
                ):
                    response_text = (
                        f"I found **{first_d['name']}** at **{first_r['name']}** "
                        f"(₹{first_d['price']}, {first_r['delivery_eta_minutes']} mins). "
                        "I haven't changed your cart or created an order preview."
                    )
                else:
                    cart_res = _call_mcp_tool_sync(user, "add_to_cart", {
                        "action": "add",
                        "dish_id": first_d["id"],
                        "quantity": 1,
                        **({"max_total_budget": budget} if budget is not None else {}),
                    })
                    tool_traces.append({"tool": "add_to_cart", "result": cart_res})

                    preview_res = _call_mcp_tool_sync(
                        user,
                        "preview_order",
                        {"max_total_budget": budget} if budget is not None else {},
                    )
                    tool_traces.append({"tool": "preview_order", "result": preview_res})

                    response_text = (
                        f"I found a great match for you at **{first_r['name']}**!\n"
                        f"• Dish: **{first_d['name']}** (₹{first_d['price']})\n"
                        f"• ETA: **{first_r['delivery_eta_minutes']} mins**\n"
                        f"• Total Amount: **₹{preview_res.get('total_amount')}**\n\n"
                        f"📋 **Order Preview Generated** (Confirmation ID: `{preview_res.get('confirmation_id')}`).\n"
                        f"Would you like me to confirm and place this order for you?"
                    )
            else:
                response_text = f"Found restaurant **{first_r['name']}**, but no dishes matched all constraints."
        else:
            rec_res = _call_mcp_tool_sync(user, "suggest_alternatives", {
                "query": user_text,
                "max_price": max(0.0, budget - 30.0) if budget is not None else None,
                "max_eta": max_eta
            })
            tool_traces.append({"tool": "suggest_alternatives", "result": rec_res})

            if rec_res.get("has_alternatives"):
                branches = rec_res.get("branches", [])
                response_text = "No exact match found. Here are safe alternative choices:\n"
                for b in branches:
                    response_text += f"• **{b['title']}**: {b['dish_name']} from {b['restaurant_name']} (₹{b['price']}, {b['delivery_eta_minutes']} mins)\n"
            else:
                response_text = "No matching restaurants or dishes found matching your criteria. Could you specify your preferred cuisine or dish?"

    for trace in tool_traces:
        trace.setdefault("executed", True)
        trace.setdefault("transport", "mcp")

    return {
        "conversation_id": conv.id,
        "message": response_text,
        "tool_traces": tool_traces
    }

def process_agent_message(
    user: User,
    user_text: str,
    conversation_id: str = None,
    db: Session = None,
    emit: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> Dict[str, Any]:
    conv = get_or_create_conversation(user.id, conversation_id, db)

    is_inj, msg_inj = detect_prompt_injection(user_text)
    if is_inj:
        log_security_event(user.id, "PROMPT_INJECTION", f"Prompt injection attempt in user message: {msg_inj}", {"input": user_text}, db)

    user_msg = Message(
        id=f"msg_{os.urandom(6).hex()}",
        conversation_id=conv.id,
        role="user",
        content=user_text
    )
    db.add(user_msg)
    db.commit()

    fallback_replaced_stream = False
    if settings.AGENT_MODE == "llm" and settings.LLM_API_KEY:
        try:
            result = process_agent_message_llm(user, user_text, conv, db, emit)
        except Exception as error:
            traceback.print_exc()
            fallback_res = process_agent_message_deterministic(user, user_text, conv, db)
            status_code = getattr(error, "status_code", None)
            fallback_reason = (
                f"LLM provider returned HTTP {status_code}; check provider credits and model limits."
                if status_code
                else "LLM provider request failed; check provider connectivity and configuration."
            )
            result = {
                "conversation_id": conv.id,
                "message": "Genie AI is temporarily unavailable, so I used the local recommendation engine instead.\n\n"
                + fallback_res["message"],
                "tool_traces": fallback_res["tool_traces"],
                "agent_mode": "local_fallback",
                "fallback_reason": fallback_reason,
                "llm_provider": settings.LLM_PROVIDER,
                "requested_model": settings.LLM_MODEL,
                "actual_model": None,
                "llm_requests": 0,
                "llm_usage": {
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "total_tokens": 0,
                    "provider_cost": None,
                },
                "llm_latency_ms": 0,
                "tool_latency_ms": 0,
            }
            if emit:
                emit({"type": "replace", "text": result["message"]})
                fallback_replaced_stream = True
    else:
        result = process_agent_message_deterministic(user, user_text, conv, db)
        result.update({
            "agent_mode": "local_fallback" if settings.AGENT_MODE == "llm" else "deterministic",
            "fallback_reason": (
                "LLM provider is not configured."
                if settings.AGENT_MODE == "llm" and not settings.LLM_API_KEY
                else None
            ),
            "llm_provider": settings.LLM_PROVIDER,
            "requested_model": settings.LLM_MODEL,
            "actual_model": None,
            "llm_requests": 0,
            "llm_usage": {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "provider_cost": None,
            },
            "llm_latency_ms": 0,
            "tool_latency_ms": 0,
        })
        if settings.AGENT_MODE == "llm" and not settings.LLM_API_KEY:
            result["message"] = "Genie AI is not configured, so I used the local recommendation engine.\n\n" + result["message"]

    if emit and result["agent_mode"] != "llm":
        emit({"type": "agent_status", "mode": result["agent_mode"], "status": "complete"})
        if not fallback_replaced_stream:
            emit({"type": "token", "text": result["message"]})

    asst_msg = Message(
        id=f"msg_{os.urandom(6).hex()}",
        conversation_id=conv.id,
        role="assistant",
        content=result["message"],
        tool_calls=result["tool_traces"]
    )
    db.add(asst_msg)
    db.commit()

    if emit:
        emit({
            "type": "complete",
            "conversation_id": conv.id,
            "agent_mode": result["agent_mode"],
            "fallback_reason": result.get("fallback_reason"),
            "llm_provider": result["llm_provider"],
            "requested_model": result["requested_model"],
            "actual_model": result["actual_model"],
            "llm_requests": result["llm_requests"],
            "llm_usage": result["llm_usage"],
            "llm_latency_ms": result["llm_latency_ms"],
            "tool_latency_ms": result["tool_latency_ms"],
            "tool_traces": result["tool_traces"],
        })

    return result
