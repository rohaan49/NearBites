"""Readiness of a seller application, shared by the queue and approval action."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Kitchen, ProofSubmission, QuizAttempt, TrainingAcknowledgement, TrainingModule, User
from .training import after_retraining, module_progress


def application_readiness(db: Session, kitchen: Kitchen) -> dict:
    owner = db.get(User, kitchen.owner_id)
    modules = db.scalars(select(TrainingModule).where(TrainingModule.active.is_(True))).all()
    lessons = []
    for module in modules:
        progress = module_progress(db, kitchen, module)
        lessons.append({
            "id": module.id,
            "title": module.title,
            "quiz_passed": progress["quiz_passed"],
            "proof_status": progress["proof_status"],
            "acknowledged": progress["acknowledged"],
            "completed": progress["completed"],
        })
    requirements = {
        "email_verified": bool(owner and owner.email_verified),
        "location_set": kitchen.latitude is not None and kitchen.longitude is not None,
        "training_complete": bool(lessons) and all(row["completed"] for row in lessons),
    }
    return {"ready": all(requirements.values()), "requirements": requirements, "lessons": lessons}


def application_readiness_many(db: Session, kitchens: list[Kitchen]) -> dict[str, dict]:
    """Read pending application progress in bounded batches for the admin queue."""
    if not kitchens:
        return {}
    modules = db.scalars(select(TrainingModule).where(TrainingModule.active.is_(True))).all()
    result: dict[str, dict] = {}
    for start in range(0, len(kitchens), 400):
        batch = kitchens[start:start + 400]
        owner_ids = [k.owner_id for k in batch]

        def latest(model):
            records = db.scalars(select(model).where(model.user_id.in_(owner_ids))
                                 .order_by(model.submitted_at.desc(), model.id.desc())).all()
            output = {}
            for record in records:
                output.setdefault((record.user_id, record.module_id), record)
            return output

        quizzes = latest(QuizAttempt)
        proofs = latest(ProofSubmission)
        acknowledgements = latest(TrainingAcknowledgement)
        owners = {owner.id: owner for owner in db.scalars(select(User).where(User.id.in_(owner_ids))).all()}
        for kitchen in batch:
            lessons = []
            for module in modules:
                key = (kitchen.owner_id, module.id)
                quiz, proof, acknowledgement = quizzes.get(key), proofs.get(key), acknowledgements.get(key)
                quiz_passed = bool(quiz and quiz.passed and after_retraining(quiz.submitted_at, kitchen))
                valid_proof = proof if proof and after_retraining(proof.submitted_at, kitchen) else None
                acknowledged = bool(module.id == "allergens" and acknowledgement
                                    and after_retraining(acknowledgement.submitted_at, kitchen))
                proof_status = "not_required" if module.id == "allergens" else valid_proof.status if valid_proof else "not_submitted"
                completed = quiz_passed and (
                    acknowledged or bool(valid_proof and valid_proof.status == "approved")
                    if module.id == "allergens" else proof_status == "approved"
                )
                lessons.append({"id": module.id, "title": module.title, "quiz_passed": quiz_passed,
                                "proof_status": proof_status, "acknowledged": acknowledged, "completed": completed})
            owner = owners.get(kitchen.owner_id)
            requirements = {
                "email_verified": bool(owner and owner.email_verified),
                "location_set": kitchen.latitude is not None and kitchen.longitude is not None,
                "training_complete": bool(lessons) and all(row["completed"] for row in lessons),
            }
            result[kitchen.id] = {"ready": all(requirements.values()), "requirements": requirements, "lessons": lessons}
    return result
