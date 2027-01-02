from typing import Any
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from ..db import get_session
from ..matching import city_matches
from ..models import CommunityGroup, CommunityGroupMember, User
from ..security import current_user

router = APIRouter(prefix="/groups", tags=["groups"])

GROUP_CATEGORIES = [
    {"key": "local_families", "label": "Local families"},
    {"key": "telugu", "label": "Telugu communities"},
    {"key": "indian", "label": "Indian communities"},
    {"key": "international", "label": "International communities"},
    {"key": "sports_cricket", "label": "Sports & cricket"},
    {"key": "weekend_activities", "label": "Weekend activities"},
    {"key": "potlucks", "label": "Potlucks"},
    {"key": "travel", "label": "Travel"},
    {"key": "home_exchanges", "label": "Home exchanges"},
    {"key": "moving_assistance", "label": "Moving assistance"},
    {"key": "gardening", "label": "Gardening"},
    {"key": "volunteering", "label": "Volunteering"},
    {"key": "buy_nothing", "label": "Buy Nothing & free sharing"},
    {"key": "neighborhood_assistance", "label": "Neighborhood assistance"},
]
_VALID_CATEGORIES = {c["key"] for c in GROUP_CATEGORIES}
_VALID_PLATFORMS = {"swapnest", "whatsapp", "facebook", "telegram"}
_ALLOWED_EXTERNAL_HOSTS = {
    "whatsapp": ("chat.whatsapp.com", "wa.me"),
    "facebook": ("facebook.com", "www.facebook.com", "m.facebook.com", "fb.com"),
    "telegram": ("t.me", "telegram.me"),
}


class CreateGroupIn(BaseModel):
    name: str = Field(min_length=3, max_length=120)
    description: str = Field(default="", max_length=1000)
    category: str
    city: str = Field(min_length=2, max_length=120)
    country: str = Field(default="", max_length=80)
    language: str = Field(default="English", max_length=60)
    platform: str = Field(default="swapnest")
    invite_url: str = Field(default="", max_length=400)
    organizer_authorized: bool = True


def _validate_invite_url(platform: str, url: str) -> str:
    cleaned = url.strip()
    if platform == "swapnest":
        return ""
    if not cleaned:
        raise HTTPException(400, f"An organizer-authorized HTTPS invite link is required for {platform} groups")
    parsed = urlparse(cleaned)
    if parsed.scheme != "https" or not parsed.hostname:
        raise HTTPException(400, "External group invite link must be a valid https:// URL")
    host = parsed.hostname.lower()
    allowed = _ALLOWED_EXTERNAL_HOSTS.get(platform, ())
    if not any(host == h or host.endswith(f".{h}") for h in allowed):
        raise HTTPException(400, f"Invite link host must match {platform}")
    return cleaned


def _group_out(g: CommunityGroup, joined_ids: set[str]) -> dict[str, Any]:
    return {
        "id": g.id,
        "creator_id": g.creator_id,
        "name": g.name,
        "description": g.description,
        "category": g.category,
        "city": g.city,
        "country": g.country,
        "language": g.language,
        "platform": g.platform,
        "invite_url": g.invite_url,
        "organizer_authorized": g.organizer_authorized,
        "member_count": g.member_count,
        "joined_by_me": g.id in joined_ids,
        "created_at": g.created_at.isoformat(),
    }


@router.get("/categories")
def list_group_categories():
    return GROUP_CATEGORIES


@router.get("")
def list_groups(
    city: str | None = None,
    category: str | None = None,
    language: str | None = None,
    platform: str | None = None,
    q: str | None = None,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    assert user.id is not None
    rows = session.exec(select(CommunityGroup).order_by(CommunityGroup.member_count.desc())).all()
    joined_rows = session.exec(
        select(CommunityGroupMember.group_id).where(CommunityGroupMember.user_id == user.id)
    ).all()
    joined_ids = set(joined_rows)
    needle = (q or "").strip().lower()
    out = []
    for g in rows:
        if city and not city_matches(g.city, city):
            continue
        if category and g.category != category:
            continue
        if language and language.strip().lower() not in g.language.lower():
            continue
        if platform and g.platform != platform:
            continue
        if needle:
            hay = f"{g.name} {g.description} {g.city} {g.country} {g.language} {g.category}".lower()
            if needle not in hay:
                continue
        out.append(_group_out(g, joined_ids))
    return out


@router.post("", status_code=201)
def create_group(
    body: CreateGroupIn,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    assert user.id is not None
    if body.category not in _VALID_CATEGORIES:
        raise HTTPException(400, "Invalid community group category")
    if body.platform not in _VALID_PLATFORMS:
        raise HTTPException(400, "Platform must be swapnest, whatsapp, facebook, or telegram")
    if not body.organizer_authorized:
        raise HTTPException(400, "Only organizer-authorized groups may be registered")
    invite_url = _validate_invite_url(body.platform, body.invite_url)

    grp = CommunityGroup(
        creator_id=user.id,
        name=body.name.strip(),
        description=body.description.strip(),
        category=body.category,
        city=body.city.strip(),
        country=body.country.strip(),
        language=body.language.strip() or "English",
        platform=body.platform,
        invite_url=invite_url,
        organizer_authorized=True,
        member_count=1,
    )
    session.add(grp)
    session.commit()
    session.refresh(grp)
    session.add(CommunityGroupMember(group_id=grp.id, user_id=user.id, role="admin"))
    session.commit()
    return _group_out(grp, {grp.id})


@router.post("/{gid}/join")
def join_group(
    gid: str,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    assert user.id is not None
    grp = session.get(CommunityGroup, gid)
    if grp is None:
        raise HTTPException(404, "Group not found")
    existing = session.exec(
        select(CommunityGroupMember).where(
            CommunityGroupMember.group_id == gid,
            CommunityGroupMember.user_id == user.id,
        )
    ).first()
    if existing is None:
        session.add(CommunityGroupMember(group_id=gid, user_id=user.id, role="member"))
        grp.member_count += 1
        session.add(grp)
        session.commit()
        session.refresh(grp)
    return _group_out(grp, {gid})


@router.delete("/{gid}/join")
def leave_group(
    gid: str,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    assert user.id is not None
    grp = session.get(CommunityGroup, gid)
    if grp is None:
        raise HTTPException(404, "Group not found")
    existing = session.exec(
        select(CommunityGroupMember).where(
            CommunityGroupMember.group_id == gid,
            CommunityGroupMember.user_id == user.id,
        )
    ).first()
    if existing is not None:
        session.delete(existing)
        grp.member_count = max(0, grp.member_count - 1)
        session.add(grp)
        session.commit()
        session.refresh(grp)
    return _group_out(grp, set())
