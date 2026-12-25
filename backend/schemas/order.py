from pydantic import BaseModel
from typing import Optional, List
import datetime

class OrderPreviewResponse(BaseModel):
    confirmation_id: str
    cart_id: str
    cart_version: int
    restaurant_id: str
    restaurant_name: str
    items: List[dict]
    subtotal: float
    delivery_fee: float
    total_amount: float
    delivery_address: str
    delivery_eta_minutes: int
    expires_at: datetime.datetime
    is_high_value: bool # total > 2000
    requires_high_value_confirmation: bool

class PlaceOrderRequest(BaseModel):
    confirmation_id: str
    high_value_confirm: Optional[bool] = False

class OrderResponse(BaseModel):
    order_id: str
    status: str
    restaurant_name: str
    total_amount: float
    delivery_address: str
    delivery_eta_minutes: int
    created_at: datetime.datetime
    items: List[dict]
    status_history: List[dict]

class CancelOrderRequest(BaseModel):
    order_id: str
    reason: Optional[str] = "User requested cancellation"
