import json
import mimetypes

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from sqlmodel import Session, or_, select

from ..db import get_session
from ..models import AuditEvent, Block, Listing, ListingImage, ModerationState, Profile, UserRole
from ..security import current_user
from ..storage import DEFAULT_SIGNED_URL_TTL, build_object_path, get_storage_client, strip_image_metadata

router = APIRouter(prefix="/media", tags=["media"])


def _is_blocked(session: Session, a: str, b: str) -> bool:
    return (
        session.exec(
            select(Block).where(
                or_(
                    (Block.blocker_id == a) & (Block.blocked_id == b),
                    (Block.blocker_id == b) & (Block.blocked_id == a),
                )
            )
        ).first()
        is not None
    )


@router.post("/upload")
async def upload_image(
    file: UploadFile = File(...),
    listing_id: str | None = Form(default=None),
    user: Profile = Depends(current_user),
    session: Session = Depends(get_session),
):
    if listing_id:
        listing = session.get(Listing, listing_id)
        if listing is None:
            raise HTTPException(404, "Listing not found")
        if listing.owner_id != user.id:
            raise HTTPException(403, "Only the listing owner can upload images")

    raw = await file.read()
    content_type = (file.content_type or "").lower()
    cleaned_bytes, mime, ext = strip_image_metadata(raw, content_type)
    object_path = build_object_path(user.id, listing_id or "profile", ext)

    storage = get_storage_client()
    storage.upload(object_path, cleaned_bytes, mime)
    signed = storage.create_signed_url(object_path, DEFAULT_SIGNED_URL_TTL)

    image_id: str | None = None
    if listing_id:
        img = ListingImage(
            listing_id=listing_id,
            object_path=object_path,
            mime_type=mime,
            size_bytes=len(cleaned_bytes),
            moderation_state=ModerationState.pending,
        )
        session.add(img)
        session.flush()
        image_id = img.id

    session.add(
        AuditEvent(
            actor_id=user.id,
            action="media.uploaded",
            target_type="listing_image" if listing_id else "media",
            target_id=image_id or object_path,
            metadata_json=json.dumps({"mime_type": mime, "size_bytes": len(cleaned_bytes)}),
        )
    )
    session.commit()

    return {
        "id": image_id,
        "object_path": object_path,
        "mime_type": mime,
        "size_bytes": len(cleaned_bytes),
        "signed_url": signed.signed_url,
        "expires_in": signed.expires_in,
    }


@router.get("/signed-url")
def get_signed_url(
    object_path: str = Query(..., min_length=5, max_length=500),
    expires_in: int = Query(default=DEFAULT_SIGNED_URL_TTL, ge=30, le=3600),
    user: Profile = Depends(current_user),
    session: Session = Depends(get_session),
):
    owner_id = object_path.split("/", 1)[0]
    if owner_id != user.id and _is_blocked(session, user.id, owner_id):
        raise HTTPException(404, "Image not found")
    storage = get_storage_client()
    signed = storage.create_signed_url(object_path, expires_in)
    return {
        "object_path": signed.object_path,
        "signed_url": signed.signed_url,
        "expires_in": signed.expires_in,
    }


@router.delete("")
def delete_image(
    object_path: str = Query(..., min_length=5, max_length=500),
    user: Profile = Depends(current_user),
    session: Session = Depends(get_session),
):
    owner_id = object_path.split("/", 1)[0]
    is_mod = user.role in (UserRole.moderator, UserRole.admin)
    if owner_id != user.id and not is_mod:
        raise HTTPException(403, "You can only delete your own images")

    storage = get_storage_client()
    storage.delete(object_path)

    row = session.exec(select(ListingImage).where(ListingImage.object_path == object_path)).first()
    if row:
        session.delete(row)

    session.add(
        AuditEvent(
            actor_id=user.id,
            action="media.deleted",
            target_type="media",
            target_id=object_path,
            metadata_json="{}",
        )
    )
    session.commit()
    return {"deleted": True, "object_path": object_path}


@router.get("/local-signed/{object_path:path}")
def serve_local_signed_image(
    object_path: str,
    exp: int = Query(...),
    sig: str = Query(...),
):
    storage = get_storage_client()
    if storage.backend != "local":
        raise HTTPException(404, "Not found")
    if not storage.verify_local_signature(object_path, exp, sig):
        raise HTTPException(403, "Signed URL expired or invalid")
    data = storage.read_local_bytes(object_path)
    mime, _ = mimetypes.guess_type(object_path)
    return Response(content=data, media_type=mime or "application/octet-stream", headers={"Cache-Control": "private, max-age=60"})
