from pydantic import BaseModel
from typing import Optional, List, Any

class AddToCartRequest(BaseModel):
    action: str = "add" # add, set_quantity, remove, replace, clear
    dish_id: Optional[str] = None
    quantity: Optional[int] = 1
    replace_dish_id: Optional[str] = None

class CartItemSchema(BaseModel):
    id: str
    dish_id: str
    name: str
    quantity: int
    price: float
    item_total: float
    veg_type: str
    jain_friendly: bool
    allergens: List[str]

class CartResponse(BaseModel):
    cart_id: str
    user_id: str
    restaurant_id: Optional[str]
    restaurant_name: Optional[str]
    version: int
    items: List[CartItemSchema]
    subtotal: float
    delivery_fee: float = 30.0
    total_amount: float
    delivery_eta_minutes: int
    budget_remaining: float
    budget_exceeded: bool
    diet_ok: bool
    allergen_ok: bool
    safety_violations: List[str] = []
