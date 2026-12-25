import datetime
import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import backend.models.cart
import backend.models.chat
import backend.models.order
import backend.models.restaurant
from backend.database import Base
from backend.models.order import Order
from backend.models.user import User
from backend.services.cart_service import get_or_create_cart
from backend.services.order_service import track_order


class UserIsolationTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.db = sessionmaker(bind=self.engine)()
        self.first = User(
            id="user-one", name="One", email="one@example.invalid",
            password_hash="unused", city="Bengaluru", diet="veg", allergens=[], budget=500,
        )
        self.second = User(
            id="user-two", name="Two", email="two@example.invalid",
            password_hash="unused", city="Bengaluru", diet="veg", allergens=[], budget=500,
        )
        self.db.add_all([self.first, self.second])
        self.db.commit()

    def tearDown(self):
        self.db.close()
        Base.metadata.drop_all(self.engine)
        self.engine.dispose()

    def test_carts_are_created_per_user(self):
        first_cart = get_or_create_cart(self.first.id, self.db)
        second_cart = get_or_create_cart(self.second.id, self.db)

        self.assertNotEqual(first_cart.id, second_cart.id)
        self.assertEqual(first_cart.user_id, self.first.id)
        self.assertEqual(second_cart.user_id, self.second.id)

    def test_user_cannot_track_another_users_order(self):
        now = datetime.datetime.utcnow()
        self.db.add(Order(
            id="order-owned-by-two",
            user_id=self.second.id,
            restaurant_id="R001",
            status="PLACED",
            total_amount=100,
            delivery_address="Private address",
            delivery_eta_minutes=20,
            created_at=now,
            updated_at=now,
        ))
        self.db.commit()

        order, message = track_order(self.first.id, "order-owned-by-two", self.db)
        self.assertIsNone(order)
        self.assertIn("Unauthorized", message)


if __name__ == "__main__":
    unittest.main()
