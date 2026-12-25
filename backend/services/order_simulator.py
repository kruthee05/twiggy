import datetime
import uuid
from sqlalchemy.orm import Session
from backend.models.order import Order, OrderStatusHistory

STATUS_STAGES = [
    ("PLACED", 0),
    ("ACCEPTED", 10),       # 10 seconds after creation
    ("PREPARING", 30),      # 30 seconds
    ("OUT_FOR_DELIVERY", 90),# 90 seconds
    ("DELIVERED", 180)     # 180 seconds
]

def update_simulated_order_status(order: Order, db: Session) -> Order:
    if order.status in ["DELIVERED", "CANCELLED"]:
        return order

    now = datetime.datetime.utcnow()
    elapsed_seconds = (now - order.created_at).total_seconds()

    target_status = "PLACED"
    for status, time_threshold in STATUS_STAGES:
        if elapsed_seconds >= time_threshold:
            target_status = status

    if target_status != order.status:
        # Check existing history to prevent duplicates
        existing_statuses = {h.status for h in order.history}

        # Add history for intermediate steps if skipped
        for status, time_threshold in STATUS_STAGES:
            if time_threshold <= elapsed_seconds:
                if status not in existing_statuses:
                    h = OrderStatusHistory(
                        id=f"osh_{uuid.uuid4().hex[:12]}",
                        order_id=order.id,
                        status=status,
                        timestamp=order.created_at + datetime.timedelta(seconds=time_threshold)
                    )
                    db.add(h)
                    existing_statuses.add(status)
                if status == target_status:
                    break

        order.status = target_status
        order.updated_at = now
        db.commit()
        db.refresh(order)

    return order
