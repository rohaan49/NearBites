# NearBites FastAPI backend

The API serves accounts, kitchens, listings, training, orders, reviews, moderation, and analytics. The route reference is [BACKEND_API.md](../BACKEND_API.md). Demo data is opt-in through the seed commands below and remains clearly labeled.

Buyer and seller workspaces use one account and one password. A buyer can create a kitchen; that account gains seller capability while keeping its buyer history and access. The selected workspace is stored in `view_preference`. An admin can sign in through the ordinary login but cannot choose a marketplace workspace or place orders.

## Local setup

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```sh
cd backend
cp .env.example .env
# Set JWT_SECRET to a unique random secret (for example: openssl rand -hex 32)
# Set BREVO_API_KEY and BREVO_SENDER_EMAIL to your Brevo API key and verified sender.
uv sync
uv run --env-file .env alembic upgrade head
uv run --env-file .env python -m app.bootstrap_content
uv run --env-file .env uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/api/v1/docs`. The default database is a persistent local SQLite file at `backend/nearbites.db`. For PostgreSQL set `DATABASE_URL=postgresql+psycopg://user:password@host:5432/nearbites` and apply migrations before starting the API.

Create the first admin from a local terminal:

```sh
ADMIN_EMAIL=you@example.com ADMIN_PASSWORD='unique-password-at-least-10-characters' uv run --env-file .env python -m app.bootstrap_admin
```

Later admins can be invited through the admin UI and Brevo email. Never put the API key, JWT secret, admin password, database, or uploaded files into Git.

## Environment

| Variable | Use |
| --- | --- |
| `DATABASE_URL` | SQLite locally or PostgreSQL through psycopg. |
| `JWT_SECRET` | Required random signing secret, at least 32 characters. |
| `FRONTEND_ORIGIN` | Exact browser origin permitted by CORS and used in invitation links. |
| `API_PUBLIC_BASE_URL` | Public `/api/v1` URL used in listing image links. |
| `BREVO_API_KEY` | Brevo transactional email API key. |
| `BREVO_SENDER_EMAIL` | Sender address verified in Brevo. |
| `UPLOAD_DIR` | Durable local folder for listing photos and private proofs; defaults to `uploads/`. |
| `UPLOAD_STORAGE` | `local` by default; set to `cloudinary` for hosted uploads. |
| `CLOUDINARY_CLOUD_NAME` | Cloudinary product environment cloud name; backend only. |
| `CLOUDINARY_API_KEY` | Cloudinary API key; backend only. |
| `CLOUDINARY_API_SECRET` | Cloudinary API secret; backend only. |
| `DELIVERY_FEE_PKR` | Current fixed delivery charge. |
| `MAX_DELIVERY_KM` | Maximum distance from kitchen to buyer's address. |

Account registration and password reset require working Brevo credentials; they do not fake delivery. In the configured app, buyers pay cash on delivery. An admin records cash receipt after delivery, which is when the order counts as paid revenue.

## Production storage with Cloudinary and SQLite

Set `UPLOAD_STORAGE=cloudinary` and the three `CLOUDINARY_*` values in your backend host's secret/environment settings. Get them from the Cloudinary Console's API Keys page. For local development, put them in `backend/.env` (which is Git-ignored); never put them in the frontend `.env`, Git, or chat. New listing images are stored as public Cloudinary assets. Training proof images and MP4s use Cloudinary's authenticated delivery type; the API checks the owner/admin before fetching a proof and does not expose a direct Cloudinary URL. Existing files already saved under `UPLOAD_DIR` remain readable from that directory, so retain or migrate those files when moving an existing installation.

SQLite is supported when the backend host provides a **persistent mounted volume**. Set `DATABASE_URL=sqlite:////data/nearbites.db` (an absolute Linux path) and mount the volume at `/data`. The database does not survive a fresh container without that volume. Use one backend instance with SQLite; do not point multiple instances at the same database file over a network share. Back up the SQLite database separately. Cloudinary stores uploads, not the database. The backend start script applies migrations on startup.

To move an existing installation, first back up the database and `UPLOAD_DIR`, set the Cloudinary variables, then run `uv run --env-file .env python -m app.migrate_uploads_to_cloudinary` from `backend/`. It updates stored file and proof references one file at a time and keeps the local copies. If a local file is missing, it stops and reports the file ID. New installations do not need this step. Fictional demo seed scripts write local sample files; run those locally for demonstrations, not as production data.

The Food Safety training module uses `models/chefcam-gloves-hairnet.onnx`, an ONNX export of the ChefCam YOLO model (`models/chefcam-gloves-hairnet.pt`), run with ONNX Runtime so the API does not need PyTorch. After retraining, re-export it with `uvx --from ultralytics==8.4.164 --with onnx --with onnxslim yolo export model=models/chefcam-gloves-hairnet.pt format=onnx imgsz=640 nms=True dynamic=True simplify=True opset=17`. A seller passes the quiz, opens the browser camera on localhost or HTTPS, and submits one frame to `POST /api/v1/seller/training/food-safety/camera-check`. The API reports hairnet and glove detections; when both are present it stores the frame privately for admin review. A model match never auto-approves training.

Packaging, Allergens, Portion Sizing, and Order Fulfilment also show a live browser camera after the quiz. The seller captures and reviews a still image, then sends the JPEG to `POST /api/v1/seller/training/{module_id}/proofs` for admin review. They can retake the photo or upload an existing photo or MP4 instead.

The seller training screen teaches five practical topics in short lessons, then shows each quiz and proof step when the seller reaches it. All quiz answers must be correct; proof is reviewed by an admin. Rejected proof can be resubmitted, and the kitchen must also receive admin approval before listings can go public. The Food Safety guidance is based on the [WHO Five Keys to Safer Food](https://www.who.int/activities/promoting-safe-food-handling/five-key-to-safer-food).

## Frontend

From the project root, install with `bun install --frozen-lockfile` and run `bun run dev --host 127.0.0.1`. The frontend reads `VITE_API_BASE_URL` and defaults to `http://127.0.0.1:8000/api/v1`.

The browser keeps only a convenience cart and session/view cache. The API checks stock, price, eligibility, delivery distance, ownership, and order status before writing anything. Existing Lovable mock account/order/proof browser records are cleared when the new frontend starts.

## Islamabad preview content

For a local preview with Islamabad-inspired names and home menus, run:

```sh
uv run --env-file .env python -m app.seed_islamabad_samples
```

This creates 10 fictional buyer profiles, 10 fictional seller profiles and kitchens, and 20 sample dishes. It can be run again without duplicating them. The app labels sample content, and sample dishes cannot be ordered.

For a fuller local presentation, run:

```sh
uv run --env-file .env python -m app.seed_demo_activity
```

For a local seller analytics walkthrough, set a private `DEMO_SELLER_PASSWORD` of at least 10 characters and run `python -m app.enable_demo_seller` with the same `.env` loaded. The fictional account is `sample-seller-1@demo.nearbites.invalid`; its sample dishes remain non-orderable. The password is never stored in the repository.

This adds five months of buyer cohorts and substantial fictional order and review history for all ten sample kitchens and all sample buyers. Each sample seller can demonstrate forecasts, dish pairs, retention, review topics, and surplus advice. Each sample buyer gets a nearby demo address, order history, reorder prompts, and recommendations. Reviews include English and Roman Urdu. The command is repeatable and only runs with a localhost frontend origin. The admin workspace starts in **Demo data** view and can switch to **Live data**; live overview and analytics exclude sample activity. All sample evidence and detector scores are explicitly fictional, never a genuine camera/model verification. The sample kitchens and dishes remain non-orderable; only the separate local checkout-test kitchen can take test orders. See [Demo data guide](../docs/DEMO_DATA_GUIDE.md) for a screen-by-screen walkthrough.

After enabling the first sample buyer and seller with your chosen local passwords, run `uv run --env-file .env python -m app.enable_all_sample_logins` to use those same respective passwords for all ten sample sellers, ten sample buyers, and six extra fictional buyers. This is localhost-only and does not reveal passwords.

For local checkout testing, create the separate orderable kitchen with three regular test dishes and one explicitly fictional surplus checkout test:

```sh
uv run --env-file .env python -m app.seed_order_test_listing
```

These listings use the normal cart, quote, and cash-on-delivery order endpoints. They are visibly labeled **Order flow test**. No meal is prepared or delivered by this seed. The command only runs with a localhost frontend origin and can be repeated without duplicates. Activity from this kitchen stays in demo analytics.

To log in as the first fictional buyer and show the seeded buyer orders, set a local password (do not commit it):

```sh
DEMO_BUYER_PASSWORD='your-local-demo-password' uv run --env-file .env python -m app.enable_demo_buyer
```

Then sign in with `sample-buyer-1@demo.nearbites.invalid` and that password. This only enables the existing local sample account; public registration still requires a normal email address.
