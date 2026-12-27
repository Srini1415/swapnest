import hashlib
import hmac
import io
import os
import pathlib
import time
from dataclasses import dataclass
from uuid import uuid4

import httpx
from fastapi import HTTPException
from PIL import Image, UnidentifiedImageError

ALLOWED_MIME_TYPES: dict[str, tuple[str, str]] = {
    "image/jpeg": ("JPEG", "jpg"),
    "image/png": ("PNG", "png"),
    "image/webp": ("WEBP", "webp"),
}
MAX_IMAGE_BYTES = int(os.getenv("MAX_IMAGE_BYTES", str(5 * 1024 * 1024)))
DEFAULT_SIGNED_URL_TTL = int(os.getenv("STORAGE_SIGNED_URL_TTL", "300"))


def storage_backend_name() -> str:
    return os.getenv("STORAGE_BACKEND", "local").strip().lower()


def strip_image_metadata(raw: bytes, content_type: str) -> tuple[bytes, str, str]:
    """Validate image bytes, verify MIME allowlist, and re-encode without EXIF/GPS metadata."""
    if content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(415, "Unsupported image type. Allowed: JPEG, PNG, WebP.")
    if len(raw) == 0:
        raise HTTPException(400, "Empty file")
    if len(raw) > MAX_IMAGE_BYTES:
        raise HTTPException(413, f"Image exceeds maximum size of {MAX_IMAGE_BYTES // (1024 * 1024)} MB")

    pil_format, ext = ALLOWED_MIME_TYPES[content_type]
    try:
        with Image.open(io.BytesIO(raw)) as img:
            img.load()
            clean = Image.new("RGB" if pil_format == "JPEG" else img.mode, img.size)
            clean.paste(img.convert("RGB") if pil_format == "JPEG" else img)
            out = io.BytesIO()
            save_kwargs = {"quality": 85} if pil_format in ("JPEG", "WEBP") else {}
            clean.save(out, format=pil_format, **save_kwargs)
            return out.getvalue(), content_type, ext
    except UnidentifiedImageError:
        raise HTTPException(400, "Invalid or corrupted image file")


def build_object_path(owner_id: str, scope: str, ext: str) -> str:
    safe_scope = "".join(c for c in scope if c.isalnum() or c in ("-", "_")) or "general"
    return f"{owner_id}/{safe_scope}/{uuid4()}.{ext}"


@dataclass
class SignedUrlResult:
    object_path: str
    signed_url: str
    expires_in: int


class StorageClient:
    """Private object storage adapter supporting Supabase Storage (staging/prod) and local dev."""

    def __init__(self) -> None:
        self.backend = storage_backend_name()
        self.local_dir = pathlib.Path(os.getenv("LOCAL_STORAGE_DIR", "./.local_media")).resolve()
        self.signing_secret = os.getenv("SECRET_KEY", "dev-only-secret-change-me-in-production-32b").encode()
        self.supabase_url = os.getenv("SUPABASE_URL", "").rstrip("/")
        self.supabase_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
        self.supabase_bucket = os.getenv("SUPABASE_STORAGE_BUCKET", "swapnest-media")

    def _assert_supabase_configured(self) -> None:
        if not self.supabase_url or not self.supabase_key:
            raise HTTPException(503, "Supabase Storage is not configured on this server")

    def _supabase_headers(self, content_type: str | None = None) -> dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self.supabase_key}",
            "apikey": self.supabase_key,
        }
        if content_type:
            headers["Content-Type"] = content_type
        return headers

    def _local_path(self, object_path: str) -> pathlib.Path:
        candidate = (self.local_dir / object_path).resolve()
        if not str(candidate).startswith(str(self.local_dir)):
            raise HTTPException(400, "Invalid object path")
        return candidate

    def sign_local_token(self, object_path: str, expires_at: int) -> str:
        msg = f"{object_path}:{expires_at}".encode()
        return hmac.new(self.signing_secret, msg, hashlib.sha256).hexdigest()

    def verify_local_signature(self, object_path: str, expires_at: int, sig: str) -> bool:
        if expires_at < int(time.time()):
            return False
        expected = self.sign_local_token(object_path, expires_at)
        return hmac.compare_digest(expected, sig)

    def upload(self, object_path: str, data: bytes, content_type: str) -> None:
        if self.backend == "supabase":
            self._assert_supabase_configured()
            url = f"{self.supabase_url}/storage/v1/object/{self.supabase_bucket}/{object_path}"
            headers = self._supabase_headers(content_type)
            headers["x-upsert"] = "false"
            res = httpx.post(url, headers=headers, content=data, timeout=20.0)
            if res.status_code not in (200, 201):
                raise HTTPException(502, "Failed to upload image to private storage")
            return

        dest = self._local_path(object_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)

    def create_signed_url(self, object_path: str, expires_in: int = DEFAULT_SIGNED_URL_TTL) -> SignedUrlResult:
        ttl = max(30, min(expires_in, 3600))
        if self.backend == "supabase":
            self._assert_supabase_configured()
            url = f"{self.supabase_url}/storage/v1/object/sign/{self.supabase_bucket}/{object_path}"
            res = httpx.post(
                url,
                headers=self._supabase_headers("application/json"),
                json={"expiresIn": ttl},
                timeout=15.0,
            )
            if res.status_code != 200:
                raise HTTPException(404, "Image not found in storage")
            signed_path = res.json().get("signedURL") or res.json().get("signedUrl")
            if not signed_path:
                raise HTTPException(502, "Storage did not return a signed URL")
            full_url = signed_path if signed_path.startswith("http") else f"{self.supabase_url}/storage/v1{signed_path}"
            return SignedUrlResult(object_path=object_path, signed_url=full_url, expires_in=ttl)

        dest = self._local_path(object_path)
        if not dest.is_file():
            raise HTTPException(404, "Image not found")
        exp = int(time.time()) + ttl
        sig = self.sign_local_token(object_path, exp)
        return SignedUrlResult(
            object_path=object_path,
            signed_url=f"/media/local-signed/{object_path}?exp={exp}&sig={sig}",
            expires_in=ttl,
        )

    def delete(self, object_path: str) -> None:
        if self.backend == "supabase":
            self._assert_supabase_configured()
            url = f"{self.supabase_url}/storage/v1/object/{self.supabase_bucket}"
            res = httpx.request(
                "DELETE",
                url,
                headers=self._supabase_headers("application/json"),
                json={"prefixes": [object_path]},
                timeout=15.0,
            )
            if res.status_code not in (200, 204):
                raise HTTPException(502, "Failed to delete image from storage")
            return

        dest = self._local_path(object_path)
        if dest.is_file():
            dest.unlink()

    def read_local_bytes(self, object_path: str) -> bytes:
        dest = self._local_path(object_path)
        if not dest.is_file():
            raise HTTPException(404, "Image not found")
        return dest.read_bytes()


def get_storage_client() -> StorageClient:
    return StorageClient()
