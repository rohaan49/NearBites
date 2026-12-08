"""Sellers own delivery and cash; admins only correct. Meal-plan quotes use per-meal prices and bookings keep theirs."""

import os
import unittest
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

os.environ.setdefault("JWT_SECRET", "test-secret-" + "x" * 32)

from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.database import Base
from app.main import seller_cash_received, seller_order_status
from app.meal_plans import PlanIn, SelectionIn, SubscriptionIn, local_today, save_plan, subscribe, subscription_quote
from app.models import Address, Dish, Kitchen, MealDelivery, MealPlan, Order, User
from app.operations import OrderCorrectionIn, admin_order_correction
from app.schemas import OrderStatusIn


class HandoffAndMealPriceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = TemporaryDirectory()
        self.engine = create_engine(f"sqlite:///{(Path(self.directory.name) / 'test.db').as_posix()}")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        db = self.db
        self.seller = User(name="Seller", email="seller@example.invalid", password_hash="x", role="seller", email_verified=True)
        self.buyer = User(name="Buyer", email="buyer@example.invalid", password_hash="x", role="buyer", email_verified=True)
        self.admin = User(name="Admin", email="admin@example.invalid", password_hash="x", role="admin", email_verified=True)
        db.add_all([self.seller, self.buyer, self.admin])
        db.flush()
        self.kitchen = Kitchen(owner_id=self.seller.id, name="Test Kitchen", chef="Seller", area="F-6",
                               latitude=33.72, longitude=73.06, status="active", training_verified=True)
        self.address = Address(user_id=self.buyer.id, label="Home", line1="Street 1", area="F-6", city="Islamabad",
                               latitude=33.72, longitude=73.06)
        db.add_all([self.kitchen, self.address])
        db.flush()
        self.daal, self.karahi = (
            Dish(kitchen_id=self.kitchen.id, name=name, description="Fresh home-cooked meal", price_pkr=price,
                 portion_size="regular", portions_available=5, portions_total=5, status="approved",
                 photo_policy_required=False)
            for name, price in (("Daal", 300), ("Karahi", 650))
        )
        db.add_all([self.daal, self.karahi])
        db.commit()

    def tearDown(self) -> None:
        self.db.close()
        self.engine.dispose()
        self.directory.cleanup()

    def test_seller_delivers_and_confirms_cash_admin_only_corrects(self) -> None:
        db = self.db
        order = Order(buyer_id=self.buyer.id, kitchen_id=self.kitchen.id, address_id=self.address.id,
                      idempotency_key="order-1", status="ready", subtotal_pkr=300, delivery_fee_pkr=80, total_pkr=380)
        db.add(order)
        db.commit()
        with self.assertRaises(HTTPException):
            seller_cash_received(order.id, self.seller, db)
        seller_order_status(order.id, OrderStatusIn(status="out_for_delivery"), self.seller, db)
        seller_order_status(order.id, OrderStatusIn(status="delivered"), self.seller, db)
        seller_cash_received(order.id, self.seller, db)
        self.assertEqual((order.status, order.payment_status), ("delivered", "paid"))

        with self.assertRaises(HTTPException):
            admin_order_correction(order.id, OrderCorrectionIn(correction="not_delivered", reason="Buyer disputes"), self.admin, db)
        admin_order_correction(order.id, OrderCorrectionIn(correction="cash_not_received", reason="Buyer says cash unpaid"), self.admin, db)
        admin_order_correction(order.id, OrderCorrectionIn(correction="not_delivered", reason="Buyer never got it"), self.admin, db)
        self.assertEqual((order.status, order.payment_status), ("out_for_delivery", "unpaid"))

    def test_quote_sums_meal_prices_and_bookings_keep_their_price(self) -> None:
        db = self.db
        menu = {"0": [self.daal.id, self.karahi.id], "1": [self.daal.id]}
        plan = save_plan(db, self.kitchen, MealPlan(kitchen_id=self.kitchen.id), PlanIn(
            name="Lunch", capacity=5, delivery_time="13:00", menu=menu, published=True,
            dish_prices={self.karahi.id: 700},
        ))
        stored = db.get(MealPlan, plan["id"])
        self.assertEqual(stored.dish_prices, {self.daal.id: 300, self.karahi.id: 700}, "unset price defaults to the listing price")
        with self.assertRaises(HTTPException):
            save_plan(db, self.kitchen, stored, PlanIn(name="Lunch", capacity=5, delivery_time="13:00", published=True,
                                                         menu={"0": [self.daal.id, self.karahi.id, self.daal.id]}))

        start = local_today() + timedelta(days=1)
        selection = SelectionIn(address_id=self.address.id, start_date=start, choices={"0": self.karahi.id, "1": self.daal.id})
        quote, schedule = subscription_quote(db, stored, selection, self.buyer)
        fee = int(os.getenv("DELIVERY_FEE_PKR", "80"))
        mondays = sum(day.weekday() == 0 for day, _ in schedule)
        tuesdays = sum(day.weekday() == 1 for day, _ in schedule)
        self.assertEqual(quote["meals_pkr"], 700 * mondays + 300 * tuesdays)
        self.assertEqual(quote["delivery_fees_pkr"], fee * len(schedule))
        self.assertEqual(quote["total_pkr"], quote["meals_pkr"] + quote["delivery_fees_pkr"])

        subscribe(stored.id, SubscriptionIn(**selection.model_dump(), quote_version=quote["quote_version"]),
                  self.buyer, db, idempotency_key="booking-1")
        save_plan(db, self.kitchen, stored, PlanIn(name="Lunch", capacity=5, delivery_time="13:00", menu=menu,
                                                   published=True, dish_prices={self.karahi.id: 900, self.daal.id: 350}))
        booked = db.scalars(select(MealDelivery.total_pkr)).all()
        self.assertEqual(sum(booked), quote["total_pkr"], "existing bookings keep the quoted prices")


if __name__ == "__main__":
    unittest.main()
