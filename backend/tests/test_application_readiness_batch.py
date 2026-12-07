"""Batched queue readiness must match the approval endpoint's single-kitchen check."""

import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.application_review import application_readiness, application_readiness_many
from app.database import Base
from app.models import Kitchen, ProofSubmission, QuizAttempt, TrainingAcknowledgement, TrainingModule, User


class ApplicationReadinessBatchTests(unittest.TestCase):
    def test_matches_single_kitchen_for_complete_and_retraining_cases(self) -> None:
        with TemporaryDirectory() as directory:
            engine = create_engine(f"sqlite:///{(Path(directory) / 'readiness.db').as_posix()}")
            Base.metadata.create_all(engine)
            now = datetime.now(timezone.utc)
            with Session(engine) as db:
                db.add_all([
                    TrainingModule(id="food-safety", title="Food Safety", description="Test", proof_instruction="Test", questions_json="[]", active=True),
                    TrainingModule(id="allergens", title="Allergens", description="Test", proof_instruction="Test", questions_json="[]", active=True),
                ])
                owners = [User(name=f"Seller {i}", email=f"readiness-{i}@example.invalid", password_hash="unused",
                               role="seller", email_verified=i != 2) for i in range(3)]
                db.add_all(owners)
                db.flush()
                kitchens = [Kitchen(owner_id=owner.id, name=f"Kitchen {i}", chef="Test", area="F-6",
                                    latitude=33.72, longitude=73.06, status="pending",
                                    retraining_at=now - timedelta(hours=1) if i == 1 else None)
                            for i, owner in enumerate(owners)]
                db.add_all(kitchens)
                db.flush()
                for owner in owners[:2]:
                    for module_id in ("food-safety", "allergens"):
                        db.add(QuizAttempt(user_id=owner.id, module_id=module_id, score=100, passed=True,
                                           submitted_at=now - timedelta(hours=2)))
                    db.add(ProofSubmission(user_id=owner.id, module_id="food-safety", filename="proof.jpg",
                                           storage_key="test", content_type="image/jpeg", status="approved",
                                           submitted_at=now - timedelta(hours=2)))
                    db.add(TrainingAcknowledgement(user_id=owner.id, module_id="allergens",
                                                   submitted_at=now - timedelta(hours=2)))
                db.commit()
                expected = {k.id: application_readiness(db, k) for k in kitchens}
                self.assertEqual(application_readiness_many(db, kitchens), expected)
                self.assertTrue(expected[kitchens[0].id]["ready"])
                self.assertFalse(expected[kitchens[1].id]["ready"])
                self.assertFalse(expected[kitchens[2].id]["ready"])
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
