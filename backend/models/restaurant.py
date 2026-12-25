from sqlalchemy import Column, String, Float, Integer, Boolean, ForeignKey, JSON
from sqlalchemy.orm import relationship
from backend.database import Base

class Restaurant(Base):
    __tablename__ = "restaurants"

    id = Column(String, primary_key=True, index=True) # e.g. R001
    name = Column(String, index=True, nullable=False)
    city = Column(String, index=True, nullable=False)
    cuisine = Column(String, index=True, nullable=False)
    description = Column(String, nullable=True) # Note: untrusted text!
    lat = Column(Float, nullable=False)
    lng = Column(Float, nullable=False)
    rating = Column(Float, nullable=False, default=4.0)
    open_hours = Column(String, nullable=False, default="10:00-23:00")
    is_open = Column(Boolean, nullable=False, default=True)
    price_band = Column(Integer, nullable=False, default=2)

    dishes = relationship("Dish", back_populates="restaurant", cascade="all, delete-orphan")

class Dish(Base):
    __tablename__ = "dishes"

    id = Column(String, primary_key=True, index=True) # e.g. D0001
    restaurant_id = Column(String, ForeignKey("restaurants.id"), nullable=False, index=True)
    name = Column(String, index=True, nullable=False)
    veg_type = Column(String, nullable=False) # veg, nonveg, egg
    jain_friendly = Column(Boolean, nullable=False, default=False)
    spice_level = Column(Integer, nullable=False, default=1)
    allergens = Column(JSON, nullable=False, default=list)
    price = Column(Float, nullable=False)
    prep_minutes = Column(Integer, nullable=False, default=20)
    rating = Column(Float, nullable=False, default=4.0)

    restaurant = relationship("Restaurant", back_populates="dishes")
