"""Profile analytics count visits once and link only later orders."""

import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.analytics import seller_insights
from app.database import Base
from app.models import Kitchen, Order, User
from app.operations import KitchenVisitIn, record_kitchen_visit
from app.security import issue_token


class ProfileVisitTests(unittest.TestCase):
    def test_deduplication_owner_exclusion_and_later_order(self) -> None:
        with TemporaryDirectory() as directory:
            engine = create_engine(f"sqlite:///{(Path(directory) / 'visits.db').as_posix()}")
            Base.metadata.create_all(engine)
            with Session(engine) as db:
                seller = User(name="Seller", email="seller@example.invalid", password_hash="unused", role="seller")
                buyer = User(name="Buyer", email="buyer@example.invalid", password_hash="unused", role="buyer")
                db.add_all([seller, buyer])
                db.flush()
                kitchen = Kitchen(owner_id=seller.id, name="Kitchen", chef="Seller", area="F-6", status="active")
                db.add(kitchen)
                db.commit()

                buyer_auth = HTTPAuthorizationCredentials(scheme="Bearer", credentials=issue_token(buyer.id, "access", 30))
                seller_auth = HTTPAuthorizationCredentials(scheme="Bearer", credentials=issue_token(seller.id, "access", 30))
                session = KitchenVisitIn(session_id=uuid4())
                self.assertEqual(record_kitchen_visit(kitchen.id, session, db, buyer_auth), {"recorded": True})
                self.assertEqual(record_kitchen_visit(kitchen.id, session, db, buyer_auth), {"recorded": False})
                self.assertEqual(record_kitchen_visit(kitchen.id, KitchenVisitIn(session_id=uuid4()), db, seller_auth), {"recorded": False})
                self.assertEqual(record_kitchen_visit(kitchen.id, KitchenVisitIn(session_id=uuid4()), db, None), {"recorded": True})
                before = seller_insights(seller, db)
                self.assertEqual(before["profile_visits"], 2)
                self.assertEqual(before["visiting_buyers"], 1)
                self.assertEqual(before["visiting_buyers_ordered"], 0)

                order = Order(buyer_id=buyer.id, kitchen_id=kitchen.id, address_id=str(uuid4()),
                              idempotency_key="visit-test", status="delivered", payment_method="cod",
                              payment_status="paid", subtotal_pkr=400, delivery_fee_pkr=0,
                              total_pkr=400, placed_at=datetime.now(timezone.utc) + timedelta(minutes=1))
                db.add(order)
                db.commit()
                after = seller_insights(seller, db)
                self.assertEqual(after["visiting_buyers_ordered"], 1)
                self.assertEqual(after["visit_to_order_rate"], 100.0)
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
