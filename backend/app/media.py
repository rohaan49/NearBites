import io
import os
import hashlib
import secrets
import logging
from urllib.error import HTTPError, URLError
from urllib.request import urlopen
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, RedirectResponse, Response
from PIL import Image, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import get_db
from .capture_quality import inspect_capture
from .models import Kitchen, ProofSubmission, StoredFile, User
from .security import current_user, decode_token, issue_token


router = APIRouter()
Db = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(current_user)]
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", "uploads")).resolve()
IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
Image.MAX_IMAGE_PIXELS = 20_000_000
CLOUDINARY_PREFIX = "cloudinary:"


def cloudinary_enabled() -> bool:
    storage = os.getenv("UPLOAD_STORAGE", "local").lower()
    if storage not in {"local", "cloudinary"}:
        raise HTTPException(503, "UPLOAD_STORAGE must be local or cloudinary")
    return storage == "cloudinary"


def cloudinary_client():
    import cloudinary

    credentials = {name: os.getenv(name) for name in ("CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET")}
    if not all(credentials.values()):
        raise HTTPException(503, "Cloudinary storage is not configured")
    cloudinary.config(
        cloud_name=credentials["CLOUDINARY_CLOUD_NAME"],
        api_key=credentials["CLOUDINARY_API_KEY"],
        api_secret=credentials["CLOUDINARY_API_SECRET"],
        secure=True,
    )
    return cloudinary


def cloudinary_asset(key: str) -> tuple[str, str, str, str]:
    try:
        resource_type, delivery_type, identifier = key[len(CLOUDINARY_PREFIX):].split(":", 2)
        public_id, extension = identifier.rsplit(".", 1)
        if resource_type not in {"image", "video"} or delivery_type not in {"upload", "authenticated"} or not public_id.startswith("nearbites/"):
            raise ValueError
        return resource_type, delivery_type, public_id, extension
    except ValueError as exc:
        raise HTTPException(404, "File not found") from exc


def cloudinary_response(key: str, content_type: str, filename: str | None = None) -> Response:
    resource_type, delivery_type, public_id, extension = cloudinary_asset(key)
    cloudinary_client()
    if delivery_type == "upload":
        import cloudinary.utils

        url, _ = cloudinary.utils.cloudinary_url(public_id, resource_type=resource_type, type="upload", format=extension, secure=True)
        return RedirectResponse(url)
    import cloudinary.utils

    url = cloudinary.utils.private_download_url(public_id, extension, resource_type=resource_type, type="authenticated", expires_at=int(datetime.now(timezone.utc).timestamp()) + 60)
    try:
        with urlopen(url, timeout=30) as remote:
            data = remote.read(25_000_001)
    except (HTTPError, URLError, TimeoutError) as exc:
        logging.exception("Cloudinary proof download failed")
        raise HTTPException(502, "Proof file is unavailable") from exc
    if len(data) > 25_000_000:
        raise HTTPException(502, "Proof file is too large")
    headers = {"Cache-Control": "private, no-store"}
    if filename:
        from urllib.parse import quote

        headers["Content-Disposition"] = f"inline; filename*=UTF-8''{quote(Path(filename).name)}"
    return Response(data, media_type=content_type, headers=headers)


def upload_to_cloudinary(data: bytes, kind: str, public: bool) -> str:
    cloudinary_client()
    import cloudinary.uploader

    resource_type = "video" if kind == "video" else "image"
    delivery_type = "upload" if public else "authenticated"
    public_id = f"nearbites/{'public' if public else 'proofs'}/{uuid4().hex}"
    try:
        result = cloudinary.uploader.upload(data, resource_type=resource_type, type=delivery_type, public_id=public_id, overwrite=False)
    except Exception as exc:
        logging.exception("Cloudinary upload failed")
        raise HTTPException(502, "Upload storage is unavailable") from exc
    return f"{CLOUDINARY_PREFIX}{resource_type}:{delivery_type}:{result['public_id']}.{result['format']}"


def save_file(db: Session, user: User, data: bytes, name: str, content_type: str, kind: str, public: bool = False) -> StoredFile:
    if kind == "image":
        if content_type not in IMAGE_TYPES or len(data) > 10_000_000:
            raise HTTPException(422, "Use a JPEG, PNG, or WebP image under 10 MB")
        try:
            with Image.open(io.BytesIO(data)) as image:
                image.verify()
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
            raise HTTPException(422, "Invalid image file") from exc
        suffix = IMAGE_TYPES[content_type]
    elif kind == "video":
        if content_type != "video/mp4" or len(data) > 25_000_000 or data[4:8] != b"ftyp":
            raise HTTPException(422, "Use an MP4 video under 25 MB")
        suffix = ".mp4"
    else:
        raise HTTPException(422, "Invalid file kind")
    if cloudinary_enabled():
        key = upload_to_cloudinary(data, kind, public)
    else:
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        key = f"{uuid4().hex}{suffix}"
        (UPLOAD_DIR / key).write_bytes(data)
    record = StoredFile(
        owner_id=user.id,
        storage_key=key,
        original_name=Path(name).name[:255],
        content_type=content_type,
        kind="public_image" if public else "proof",
    )
    db.add(record)
    db.flush()
    return record


@router.post("/uploads/images", status_code=201)
async def upload_image(
    request: Request,
    file: Annotated[UploadFile, File()],
    user: CurrentUser,
    db: Db,
) -> dict:
    if not user.email_verified or db.scalar(select(Kitchen.id).where(Kitchen.owner_id == user.id)) is None:
        raise HTTPException(403, "Seller account required")
    data = await file.read(10_000_001)
    record = save_file(db, user, data, file.filename or "image", file.content_type or "", "image", public=True)
    db.commit()
    return {
        "id": record.id,
        "url": str(request.url_for("public_image", file_id=record.id)),
        "content_type": record.content_type,
    }


@router.post("/uploads/camera-challenge")
def camera_challenge(user: CurrentUser, db: Db) -> dict:
    if not user.email_verified or db.scalar(select(Kitchen.id).where(Kitchen.owner_id == user.id)) is None:
        raise HTTPException(403, "Seller account required")
    code = f"{secrets.randbelow(1000000):06d}"
    return {"code": code, "token": issue_token(user.id, "dish_camera_challenge", 10, extra={"code": code})}


@router.post("/uploads/camera-images", status_code=201)
async def upload_camera_image(
    request: Request,
    file: Annotated[UploadFile, File()],
    challenge_token: Annotated[str, Form()],
    user: CurrentUser,
    db: Db,
) -> dict:
    if not user.email_verified or db.scalar(select(Kitchen.id).where(Kitchen.owner_id == user.id)) is None:
        raise HTTPException(403, "Seller account required")
    claims = decode_token(challenge_token, "dish_camera_challenge")
    if claims["sub"] != user.id or not str(claims.get("code", "")).isdigit():
        raise HTTPException(403, "Start a new photo challenge")
    if file.content_type not in IMAGE_TYPES:
        raise HTTPException(422, "Capture a JPEG, PNG, or WebP image")
    data = await file.read(10_000_001)
    if not data or len(data) > 10_000_000:
        raise HTTPException(422, "Camera image must be under 10 MB")
    try:
        _, issue = inspect_capture(data)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if issue:
        raise HTTPException(422, issue)
    digest = hashlib.sha256(data).hexdigest()
    if db.scalar(select(StoredFile.id).where(StoredFile.sha256 == digest)):
        raise HTTPException(409, "This exact image was uploaded before. Capture today's food again")
    record = save_file(db, user, data, "fresh-dish.jpg", file.content_type, "image", public=True)
    record.source = "camera"
    record.challenge_code = claims["code"]
    record.sha256 = digest
    record.created_at = datetime.now(timezone.utc)
    db.commit()
    return {"url": str(request.url_for("public_image", file_id=record.id)), "captured_at": record.created_at}


@router.get("/media/{file_id}")
def public_image(file_id: str, db: Db) -> Response:
    record = db.get(StoredFile, file_id)
    if record is None or record.kind != "public_image":
        raise HTTPException(404, "Image not found")
    if record.storage_key.startswith(CLOUDINARY_PREFIX):
        return cloudinary_response(record.storage_key, record.content_type)
    path = UPLOAD_DIR / record.storage_key
    if not path.is_file():
        raise HTTPException(404, "Image not found")
    return FileResponse(path, media_type=record.content_type)


@router.get("/training/proofs/{proof_id}/file")
def proof_file(proof_id: str, user: CurrentUser, db: Db) -> Response:
    proof = db.get(ProofSubmission, proof_id)
    if proof is None or (proof.user_id != user.id and user.role != "admin"):
        raise HTTPException(404, "Proof not found")
    if proof.storage_key.startswith(CLOUDINARY_PREFIX):
        return cloudinary_response(proof.storage_key, proof.content_type, proof.filename)
    path = UPLOAD_DIR / proof.storage_key
    if not path.is_file():
        raise HTTPException(404, "Proof file not found")
    return FileResponse(path, media_type=proof.content_type, filename=proof.filename)
