"""Cloudinary storage boundary without an external account or network request."""

import io
import os
import sys
from pathlib import Path
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def test_cloudinary_upload_and_private_delivery() -> None:
    with patch.dict(os.environ, {"JWT_SECRET": "test-only-secret-of-at-least-32-characters"}):
        from app import media

    image = Image.new("RGB", (10, 10), "white")
    out = io.BytesIO()
    image.save(out, format="JPEG")
    credentials = {
        "UPLOAD_STORAGE": "cloudinary",
        "CLOUDINARY_CLOUD_NAME": "test-cloud",
        "CLOUDINARY_API_KEY": "test-key",
        "CLOUDINARY_API_SECRET": "test-secret",
    }
    with patch.dict(os.environ, credentials), patch("cloudinary.uploader.upload") as upload:
        upload.return_value = {"public_id": "nearbites/proofs/abc", "format": "jpg"}
        key = media.upload_to_cloudinary(out.getvalue(), "image", False)
        assert key == "cloudinary:image:authenticated:nearbites/proofs/abc.jpg"
        assert upload.call_args.kwargs["type"] == "authenticated"
        assert upload.call_args.kwargs["resource_type"] == "image"

        class Download:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                pass

            def read(self, limit):
                assert limit == 25_000_001
                return out.getvalue()

        with patch("app.media.urlopen", return_value=Download()) as download:
            response = media.cloudinary_response(key, "image/jpeg", "proof.jpg")
            assert response.body == out.getvalue()
            assert response.headers["cache-control"] == "private, no-store"
            assert "type=authenticated" in download.call_args.args[0]

        upload.return_value = {"public_id": "nearbites/public/xyz", "format": "jpg"}
        public_key = media.upload_to_cloudinary(out.getvalue(), "image", True)
        assert upload.call_args.kwargs["type"] == "upload"
        response = media.cloudinary_response(public_key, "image/jpeg")
        assert response.status_code == 307
        assert response.headers["location"].startswith("https://res.cloudinary.com/test-cloud/image/upload/")
