"""Surplus deadlines must be checked again at checkout, not only on the card."""

import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.main import priced_lines, surplus_window_open, validate_surplus_window
from app.models import Address, Dish, Kitchen, User


class SurplusWindowTests(unittest.TestCase):
    def test_seller_must_supply_valid_window(self) -> None:
        now = datetime.now(timezone.utc)
        validate_surplus_window(True, now - timedelta(hours=1), now + timedelta(hours=2))
        for prepared, deadline in [
            (None, now + timedelta(hours=1)),
            (now, now - timedelta(minutes=1)),
            (now, now + timedelta(hours=25)),
        ]:
            with self.assertRaises(HTTPException):
                validate_surplus_window(True, prepared, deadline)

    def test_checkout_refuses_expired_surplus_but_allows_open_window(self) -> None:
        with TemporaryDirectory() as directory:
            engine = create_engine(f"sqlite:///{(Path(directory) / 'surplus.db').as_posix()}")
            Base.metadata.create_all(engine)
            now = datetime.now(timezone.utc)
            with Session(engine) as db:
                seller = User(name="Seller", email="surplus-seller@example.invalid", password_hash="unused", role="seller")
                buyer = User(name="Buyer", email="surplus-buyer@example.invalid", password_hash="unused", role="buyer")
                db.add_all([seller, buyer])
                db.flush()
                kitchen = Kitchen(owner_id=seller.id, name="Test Kitchen", chef="Seller", area="F-6",
                                  latitude=33.72, longitude=73.06, status="active", training_verified=True)
                address = Address(user_id=buyer.id, label="Home", line1="Street 1", area="F-6", city="Islamabad",
                                  latitude=33.72, longitude=73.06)
                db.add_all([kitchen, address])
                db.flush()
                dish = Dish(kitchen_id=kitchen.id, name="Extra meal", description="Extra prepared portion",
                            price_pkr=350, portion_size="regular", portions_available=2, portions_total=2,
                            status="approved", is_surplus=True, prepared_at=now - timedelta(hours=2),
                            order_by=now + timedelta(hours=1), photo_policy_required=False)
                db.add(dish)
                db.commit()
                lines = [SimpleNamespace(dish_id=dish.id, quantity=1)]
                self.assertTrue(surplus_window_open(dish))
                self.assertEqual(priced_lines(db, lines, address.id, buyer.id)[1], 350)
                dish.order_by = now - timedelta(minutes=1)
                db.commit()
                self.assertFalse(surplus_window_open(dish))
                with self.assertRaises(HTTPException) as raised:
                    priced_lines(db, lines, address.id, buyer.id)
                self.assertEqual(raised.exception.status_code, 409)
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
