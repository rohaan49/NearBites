"""A large queue stays ordered and keeps correct totals across pages and data scopes."""

import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.models import Dish, Kitchen, User
from app.review_queue import review_queue


class ReviewQueuePageTests(unittest.TestCase):
    def test_pages_are_stable_and_scoped(self) -> None:
        with TemporaryDirectory() as directory:
            engine = create_engine(f"sqlite:///{(Path(directory) / 'queue.db').as_posix()}")
            Base.metadata.create_all(engine)
            with Session(engine) as db:
                admin = User(name="Admin", email="queue-admin@example.org", password_hash="unused", role="admin")
                demo_owner = User(name="Demo", email="queue-owner@demo.nearbites.invalid", password_hash="unused", role="seller")
                live_owner = User(name="Live", email="queue-owner@example.org", password_hash="unused", role="seller")
                db.add_all([admin, demo_owner, live_owner])
                db.flush()
                pending = Kitchen(owner_id=demo_owner.id, name="Pending Demo", chef="Demo", area="F-6", status="pending")
                live = Kitchen(owner_id=live_owner.id, name="Live Kitchen", chef="Live", area="F-7", status="active")
                db.add_all([pending, live])
                db.flush()
                submitted = datetime.now(timezone.utc)
                db.add_all([
                    Dish(kitchen_id=pending.id, name=f"Dish {number}", description="Fictional queue case",
                         price_pkr=100, portion_size="regular", portions_available=1, portions_total=1,
                         status="pending_review", created_at=submitted, review_requested_at=submitted)
                    for number in range(30)
                ])
                db.add(Dish(kitchen_id=live.id, name="Live Dish", description="Separate data scope",
                            price_pkr=100, portion_size="regular", portions_available=1, portions_total=1,
                            status="pending_review", created_at=submitted, review_requested_at=submitted))
                db.commit()

                first = review_queue(admin, db, demo=True, limit=25, offset=0)
                second = review_queue(admin, db, demo=True, limit=25, offset=25)
                self.assertEqual(first["summary"]["open"], 31)
                self.assertEqual(second["summary"], first["summary"])
                self.assertEqual(len(first["items"]), 25)
                self.assertEqual(len(second["items"]), 6)
                self.assertTrue(first["page"]["has_more"])
                self.assertFalse(second["page"]["has_more"])
                self.assertEqual(first["items"][0]["type"], "kitchen")
                self.assertIsNotNone(first["items"][0]["application"])
                ids = [(item["type"], item["id"]) for item in first["items"] + second["items"]]
                self.assertEqual(len(ids), len(set(ids)))
                live_page = review_queue(admin, db, demo=False, limit=25, offset=0)
                self.assertEqual(live_page["summary"]["open"], 1)
                self.assertEqual(live_page["items"][0]["title"], "Live Dish")
                for bad_limit, bad_offset in ((0, 0), (101, 0), (25, -1)):
                    with self.assertRaises(HTTPException):
                        review_queue(admin, db, demo=True, limit=bad_limit, offset=bad_offset)
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
