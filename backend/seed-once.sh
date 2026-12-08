#!/bin/sh
# Seeds the fictional demo data once (skipped when the sample kitchens exist), adds the demo meal plans, then moves files to Cloudinary.
set -eu
if .venv/bin/python -c "import sys; from sqlalchemy import select; from app.database import SessionLocal; from app.models import User; sys.exit(0 if SessionLocal().scalar(select(User.id).where(User.email == 'sample-seller-1@demo.nearbites.invalid')) else 1)"; then
  echo "already seeded"
else
  .venv/bin/python -m app.seed_islamabad_samples
  # seed_demo_activity also creates the order-flow test kitchen, which refuses non-localhost origins.
  FRONTEND_ORIGIN=http://127.0.0.1:8080 .venv/bin/python -m app.seed_demo_activity
  echo "seed done"
fi
# Repeatable: adds the fictional demo meal plans if they are missing.
FRONTEND_ORIGIN=http://127.0.0.1:8080 .venv/bin/python -m app.seed_meal_plan_demo
.venv/bin/python -m app.migrate_uploads_to_cloudinary
