import json
import mimetypes

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy import or_
from sqlmodel import Session, select

from ..db import get_session
from ..models import AuditEvent, CommunityListing, MediaObject, User, UserBlock
from ..security import current_user
from ..storage import build_object_path, get_storage_client, strip_image_metadata

router = APIRouter(prefix="/media", tags=["media"])


@router.post("/upload", status_code=201)
async def upload_image(
    file: UploadFile = File(...),
    scope: str = Form("general"),
    listing_id: str | None = Form(None),
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    if scope not in ("avatar", "listing", "general"):
        raise HTTPException(400, "Invalid upload scope")

    raw = await file.read()
    content_type = (file.content_type or "").lower()
    cleaned_bytes, normalized_mime, ext = strip_image_metadata(raw, content_type)
    object_path = build_object_path(str(user.id), scope, ext)

    listing: CommunityListing | None = None
    if listing_id:
        listing = session.get(CommunityListing, listing_id)
        if not listing or listing.owner_id != user.id:
            raise HTTPException(404, "Listing not found")

    storage = get_storage_client()
    storage.upload(object_path, cleaned_bytes, normalized_mime)

    media_row = MediaObject(
        owner_id=user.id,
        scope=scope,
        object_path=object_path,
        mime_type=normalized_mime,
        size_bytes=len(cleaned_bytes),
    )
    session.add(media_row)

    if scope == "avatar":
        user.avatar_url = object_path
        session.add(user)
    elif listing is not None:
        photos = listing.photos
        if len(photos) < 5:
            photos.append(object_path)
            listing.photos_json = json.dumps(photos)
            session.add(listing)

    session.add(
        AuditEvent(
            actor_id=user.id,
            action="media.uploaded",
            target_type=scope,
            target_id=object_path,
            metadata_json=json.dumps({"size_bytes": len(cleaned_bytes), "mime_type": normalized_mime}),
        )
    )
    session.commit()

    signed = storage.create_signed_url(object_path)
    return {
        "object_path": object_path,
        "mime_type": normalized_mime,
        "size_bytes": len(cleaned_bytes),
        "signed_url": signed.signed_url,
        "expires_in": signed.expires_in,
    }


@router.get("/signed-url")
def get_signed_url(
    object_path: str = Query(..., min_length=3, max_length=300),
    expires_in: int = Query(default=300, ge=30, le=3600),
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    parts = object_path.strip("/").split("/")
    if len(parts) < 3:
        raise HTTPException(400, "Invalid object path")
    try:
        owner_id = int(parts[0])
    except ValueError:
        raise HTTPException(400, "Invalid object owner")

    if owner_id != user.id:
        blocked = session.exec(
            select(UserBlock).where(
                or_(
                    (UserBlock.blocker_id == user.id) & (UserBlock.blocked_id == owner_id),
                    (UserBlock.blocker_id == owner_id) & (UserBlock.blocked_id == user.id),
                )
            )
        ).first()
        if blocked:
            raise HTTPException(403, "Access denied")

    signed = get_storage_client().create_signed_url(object_path, expires_in=expires_in)
    return {"object_path": object_path, "signed_url": signed.signed_url, "expires_in": signed.expires_in}


@router.delete("")
def delete_image(
    object_path: str = Query(..., min_length=3, max_length=300),
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    parts = object_path.strip("/").split("/")
    if len(parts) < 3:
        raise HTTPException(400, "Invalid object path")
    try:
        owner_id = int(parts[0])
    except ValueError:
        raise HTTPException(400, "Invalid object owner")

    if owner_id != user.id and user.role not in ("moderator", "admin"):
        raise HTTPException(403, "Not authorized to delete this object")

    get_storage_client().delete(object_path)

    row = session.exec(select(MediaObject).where(MediaObject.object_path == object_path)).first()
    if row:
        session.delete(row)

    if user.avatar_url == object_path:
        user.avatar_url = ""
        session.add(user)

    session.add(
        AuditEvent(
            actor_id=user.id,
            action="media.deleted",
            target_type="media",
            target_id=object_path,
        )
    )
    session.commit()
    return {"deleted": True, "object_path": object_path}


@router.get("/local-signed/{object_path:path}")
def serve_local_signed(object_path: str, exp: int, sig: str):
    storage = get_storage_client()
    if not storage.verify_local_signature(object_path, exp, sig):
        raise HTTPException(403, "Invalid or expired media link")
    data = storage.read_local_bytes(object_path)
    mime, _ = mimetypes.guess_type(object_path)
    return Response(content=data, media_type=mime or "application/octet-stream")
