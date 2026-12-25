import json
import os
import sys

# Ensure backend can be imported
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.database import SessionLocal, engine, Base
from backend.models.restaurant import Restaurant, Dish

def seed_db(dataset_dir: str = None):
    if not dataset_dir:
        # The versioned directory is the canonical Twiggy catalogue. Keep the
        # unversioned copy for compatibility, but seed from the official source.
        dataset_dir = os.path.abspath(os.path.join(
            os.path.dirname(__file__), "..", "dataset", "twiggy_genie_v1"
        ))

    restaurants_path = os.path.join(dataset_dir, "restaurants.json")
    dishes_path = os.path.join(dataset_dir, "dishes.json")

    if not os.path.exists(restaurants_path) or not os.path.exists(dishes_path):
        print(f"Error: Dataset files not found in {dataset_dir}")
        return

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        with open(restaurants_path, "r", encoding="utf-8") as f:
            restaurants_data = json.load(f)

        with open(dishes_path, "r", encoding="utf-8") as f:
            dishes_data = json.load(f)

        print(f"Seeding {len(restaurants_data)} restaurants...")
        existing_r_ids = {r.id for r in db.query(Restaurant.id).all()}

        for r_item in restaurants_data:
            if r_item["id"] in existing_r_ids:
                continue
            r = Restaurant(
                id=r_item["id"],
                name=r_item["name"],
                city=r_item["city"],
                cuisine=r_item["cuisine"],
                description=r_item.get("description", ""),
                lat=float(r_item["lat"]),
                lng=float(r_item["lng"]),
                rating=float(r_item.get("rating", 4.0)),
                open_hours=r_item.get("open_hours", "10:00-23:00"),
                is_open=bool(r_item.get("is_open", True)),
                price_band=int(r_item.get("price_band", 2))
            )
            db.add(r)

        db.commit()

        print(f"Seeding {len(dishes_data)} dishes...")
        existing_d_ids = {d.id for d in db.query(Dish.id).all()}

        dish_objects = []
        for d_item in dishes_data:
            if d_item["id"] in existing_d_ids:
                continue

            allergens = d_item.get("allergens", [])
            if isinstance(allergens, str):
                allergens = [a.strip() for a in allergens.split(";") if a.strip()]

            d = Dish(
                id=d_item["id"],
                restaurant_id=d_item["restaurant_id"],
                name=d_item["name"],
                veg_type=d_item.get("veg_type", "veg"),
                jain_friendly=bool(d_item.get("jain_friendly", False)),
                spice_level=int(d_item.get("spice_level", 1)),
                allergens=allergens,
                price=float(d_item["price"]),
                prep_minutes=int(d_item.get("prep_minutes", 20)),
                rating=float(d_item.get("rating", 4.0))
            )
            dish_objects.append(d)

        # Batch insert for performance
        if dish_objects:
            db.bulk_save_objects(dish_objects)
            db.commit()

        print("Seeding completed successfully!")
    except Exception as e:
        db.rollback()
        print(f"Seeding failed: {e}")
        raise e
    finally:
        db.close()

if __name__ == "__main__":
    seed_db()
