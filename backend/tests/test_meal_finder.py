"""Grounded meal finder excludes unavailable meals and explains only stored evidence."""

import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.meal_finder import find_meals, parse_request
from app.models import Address, Dish, Kitchen, User


class MealFinderTests(unittest.TestCase):
    def test_english_urdu_and_roman_urdu_requests(self) -> None:
        self.assertEqual(parse_request("best biryani in town under Rs 600")["dishes"], ["biryani"])
        self.assertEqual(parse_request("مجھے 600 روپے سے کم بریانی چاہیے")["max_price_pkr"], 600)
        self.assertTrue(parse_request("mujhe daal mere paas chahiye")["near_me"])
        self.assertEqual(parse_request("halwa puri in F-7")["area"], "F-7")
        self.assertTrue(parse_request("extra portions under 500")["surplus_only"])
        self.assertEqual(parse_request("extra portions under 500")["keywords"], [])
        self.assertTrue(parse_request("peanut allergy biryani")["unsupported_dietary_request"])

    def test_only_orderable_dishes_are_returned(self) -> None:
        with TemporaryDirectory() as directory:
            engine = create_engine(f"sqlite:///{(Path(directory) / 'finder.db').as_posix()}")
            Base.metadata.create_all(engine)
            with Session(engine) as db:
                owner = User(name="Owner", email="owner@example.invalid", password_hash="unused", role="seller")
                preview_owner = User(name="Preview", email="preview@demo.nearbites.invalid", password_hash="unused", role="seller")
                buyer = User(name="Buyer", email="buyer@example.invalid", password_hash="unused", role="buyer")
                db.add_all([owner, preview_owner, buyer])
                db.flush()
                kitchen = Kitchen(owner_id=owner.id, name="Home Kitchen", chef="Owner", area="F-7",
                                  latitude=33.72, longitude=73.06, status="active", training_verified=True)
                preview = Kitchen(owner_id=preview_owner.id, name="Sample Kitchen", chef="Preview", area="F-7",
                                  latitude=33.72, longitude=73.06, status="sample")
                db.add_all([kitchen, preview])
                db.flush()
                db.add(Address(user_id=buyer.id, label="Home", line1="Street 1", area="F-7", city="Islamabad",
                               latitude=33.72, longitude=73.06, is_default=True))
                now = datetime.now(timezone.utc)
                dishes = [
                    Dish(kitchen_id=kitchen.id, name="Chicken Biryani", description="Rice and chicken", price_pkr=520,
                         portion_size="regular", portions_available=4, portions_total=4, status="approved"),
                    Dish(kitchen_id=kitchen.id, name="Expensive Biryani", price_pkr=800, portion_size="regular",
                         portions_available=4, portions_total=4, status="approved"),
                    Dish(kitchen_id=kitchen.id, name="Expired Biryani", price_pkr=400, portion_size="regular",
                         portions_available=4, portions_total=4, status="approved", is_surplus=True,
                         prepared_at=now - timedelta(hours=3), order_by=now - timedelta(hours=1)),
                    Dish(kitchen_id=preview.id, name="Sample Biryani", price_pkr=200, portion_size="regular",
                         portions_available=4, portions_total=4, status="sample"),
                    Dish(kitchen_id=kitchen.id, name="Old photo Biryani", price_pkr=450, portion_size="regular",
                         portions_available=4, portions_total=4, status="approved", photo_policy_required=True,
                         photo_captured_at=now - timedelta(days=2)),
                    Dish(kitchen_id=kitchen.id, name="Extra Daal", price_pkr=350, portion_size="regular",
                         portions_available=2, portions_total=2, status="approved", is_surplus=True,
                         prepared_at=now - timedelta(hours=1), order_by=now + timedelta(hours=2)),
                ]
                db.add_all(dishes)
                db.commit()
                result = find_meals(db, "best biryani under Rs 600 near me", buyer=buyer)
                self.assertEqual(result["total_matches"], 1)
                self.assertEqual(result["items"][0]["dish"]["name"], "Chicken Biryani")
                self.assertEqual(result["items"][0]["evidence"]["kitchen_review_count"], 0)
                self.assertEqual(find_meals(db, "biryani near me")["message"], "need_location")
                self.assertEqual(find_meals(db, "vegan biryani")["message"], "dietary_not_verified")
                surplus = find_meals(db, "extra portions under Rs 500", buyer=buyer)
                self.assertEqual([item["dish"]["name"] for item in surplus["items"]], ["Extra Daal"])
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
