"""Copy existing local uploads to Cloudinary and update their database references.

Run only after configuring Cloudinary and backing up the SQLite database and uploads.
The local files are intentionally retained after migration.
"""

from sqlalchemy import select, update

from .database import SessionLocal
from .media import CLOUDINARY_PREFIX, UPLOAD_DIR, cloudinary_enabled, upload_to_cloudinary
from .models import ProofSubmission, StoredFile


def main() -> None:
    if not cloudinary_enabled():
        raise SystemExit("Set UPLOAD_STORAGE=cloudinary before migrating")
    migrated = 0
    with SessionLocal() as db:
        files = db.scalars(select(StoredFile).order_by(StoredFile.id)).all()
        for file in files:
            if file.storage_key.startswith(CLOUDINARY_PREFIX):
                continue
            source = UPLOAD_DIR / file.storage_key
            if not source.is_file():
                raise SystemExit(f"Missing local upload for file ID {file.id}; migration stopped")
            if not source.resolve().is_relative_to(UPLOAD_DIR):
                raise SystemExit(f"Invalid local upload path for file ID {file.id}")
            old_key = file.storage_key
            kind = "video" if file.content_type == "video/mp4" else "image"
            new_key = upload_to_cloudinary(source.read_bytes(), kind, file.kind == "public_image")
            file.storage_key = new_key
            db.execute(update(ProofSubmission).where(ProofSubmission.storage_key == old_key).values(storage_key=new_key))
            db.commit()
            migrated += 1
    print(f"Migrated {migrated} local uploads to Cloudinary. Local copies were retained.")


if __name__ == "__main__":
    main()
