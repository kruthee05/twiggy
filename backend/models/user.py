import datetime
from sqlalchemy import Column, String, Float, DateTime, JSON
from backend.database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    delivery_address = Column(String, nullable=False, default="Default Address")
    city = Column(String, index=True, nullable=False, default="Bengaluru")
    lat = Column(Float, nullable=True)
    lng = Column(Float, nullable=True)
    diet = Column(String, nullable=False, default="veg") # veg, nonveg, jain, eggetarian
    allergens = Column(JSON, nullable=False, default=list) # e.g. ["peanut", "dairy"]
    budget = Column(Float, nullable=False, default=500.0)
    preferred_spice_level = Column(Float, nullable=True, default=3.0)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
