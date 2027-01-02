"""Private bookmarks, likes, comments, follows, and notification preferences.

All free social actions strictly enforce bidirectional blocks, content safety,
private save ownership, and zero impact on home-exchange credits.
"""

import os

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, or_
from sqlmodel import Session, func, select

from ..db import get_session
from ..models import (
    CommunityListing,
    CommunityMessage,
    CommunityOffer,
    Home,
    ListingComment,
    ListingLike,
    Message,
    NotificationPref,
    SavedItem,
    Swap,
    User,
    UserBlock,
    UserFollow,
    utcnow,
)
from ..schemas import CommentIn, NotificationPrefPatch, TargetRefIn
from ..security import current_user
from ..serializers import community_listing_out, home_brief
from .community import _blocked_ids, _check_content_safety, _is_blocked_pair

router = APIRouter(tags=["social"])


def _resolve_target_owner(session: Session, target_type: str, target_id: str) -> int:
    if target_type == "community":
        lst = session.get(CommunityListing, target_id)
        if not lst or lst.moderation_state == "rejected":
            raise HTTPException(404, "Listing not found")
        return lst.owner_id
    if target_type == "home":
        try:
            hid = int(target_id)
        except ValueError:
            raise HTTPException(404, "Home not found")
        home = session.get(Home, hid)
        if not home or not home.active:
            raise HTTPException(404, "Home not found")
        return home.owner_id
    raise HTTPException(400, "Unsupported target type")


def _get_or_create_prefs(session: Session, user_id: int) -> NotificationPref:
    prefs = session.get(NotificationPref, user_id)
    if not prefs:
        prefs = NotificationPref(user_id=user_id)
        session.add(prefs)
        session.commit()
        session.refresh(prefs)
    return prefs


# ---------- Private Bookmarks (strictly owner-scoped) ----------


@router.get("/saves")
def list_my_saves(user: User = Depends(current_user), session: Session = Depends(get_session)):
    blocked = _blocked_ids(session, user.id)
    rows = session.exec(
        select(SavedItem).where(SavedItem.user_id == user.id).order_by(SavedItem.created_at.desc())
    ).all()
    community_items = []
    homes = []
    for row in rows:
        if row.target_type == "community":
            lst = session.get(CommunityListing, row.target_id)
            if lst and lst.owner_id not in blocked and lst.moderation_state == "approved":
                community_items.append(community_listing_out(session, lst, viewer_id=user.id))
        elif row.target_type == "home":
            try:
                home = session.get(Home, int(row.target_id))
            except ValueError:
                home = None
            if home and home.active and home.owner_id not in blocked:
                homes.append(home_brief(session, home))
    return {"community": community_items, "homes": homes, "count": len(community_items) + len(homes)}


@router.post("/saves")
def save_item(body: TargetRefIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
    owner_id = _resolve_target_owner(session, body.target_type, body.target_id)
    if _is_blocked_pair(session, user.id, owner_id):
        raise HTTPException(403, "Interaction is blocked")
    existing = session.exec(
        select(SavedItem).where(
            SavedItem.user_id == user.id,
            SavedItem.target_type == body.target_type,
            SavedItem.target_id == body.target_id,
        )
    ).first()
    if not existing:
        session.add(SavedItem(user_id=user.id, target_type=body.target_type, target_id=body.target_id))
        session.commit()
    return {"saved": True, "target_type": body.target_type, "target_id": body.target_id}


@router.delete("/saves/{target_type}/{target_id}")
def unsave_item(target_type: str, target_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)):
    session.exec(
        delete(SavedItem).where(
            SavedItem.user_id == user.id,
            SavedItem.target_type == target_type,
            SavedItem.target_id == target_id,
        )
    )
    session.commit()
    return {"saved": False, "target_type": target_type, "target_id": target_id}


# ---------- Likes (free reactions, block-aware) ----------


@router.post("/likes/toggle")
def toggle_like(body: TargetRefIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
    owner_id = _resolve_target_owner(session, body.target_type, body.target_id)
    if _is_blocked_pair(session, user.id, owner_id):
        raise HTTPException(403, "Interaction is blocked")
    existing = session.exec(
        select(ListingLike).where(
            ListingLike.user_id == user.id,
            ListingLike.target_type == body.target_type,
            ListingLike.target_id == body.target_id,
        )
    ).first()
    if existing:
        session.delete(existing)
        liked = False
    else:
        session.add(ListingLike(user_id=user.id, target_type=body.target_type, target_id=body.target_id))
        liked = True
    session.commit()
    count = session.exec(
        select(func.count(ListingLike.id)).where(
            ListingLike.target_type == body.target_type,
            ListingLike.target_id == body.target_id,
        )
    ).one()
    return {"liked": liked, "like_count": int(count)}


# ---------- Public Listing Comments (content-filtered & block-aware) ----------


@router.get("/comments/{target_type}/{target_id}")
def list_comments(target_type: str, target_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)):
    owner_id = _resolve_target_owner(session, target_type, target_id)
    if _is_blocked_pair(session, user.id, owner_id):
        raise HTTPException(403, "Interaction is blocked")
    blocked = _blocked_ids(session, user.id)
    rows = session.exec(
        select(ListingComment)
        .where(ListingComment.target_type == target_type, ListingComment.target_id == target_id)
        .order_by(ListingComment.created_at.asc())
    ).all()
    out = []
    for r in rows:
        if r.user_id in blocked:
            continue
        author = session.get(User, r.user_id)
        if not author or author.account_status == "deleted":
            continue
        out.append(
            {
                "id": r.id,
                "user_id": r.user_id,
                "author_name": author.name,
                "author_avatar": author.avatar_url,
                "body": r.body,
                "mine": r.user_id == user.id,
                "created_at": r.created_at.isoformat(),
            }
        )
    return out


@router.post("/comments", status_code=201)
def create_comment(body: CommentIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
    owner_id = _resolve_target_owner(session, body.target_type, body.target_id)
    if _is_blocked_pair(session, user.id, owner_id):
        raise HTTPException(403, "Interaction is blocked")
    _check_content_safety(body.body)
    comment = ListingComment(
        user_id=user.id,
        target_type=body.target_type,
        target_id=body.target_id,
        body=body.body.strip(),
    )
    session.add(comment)
    session.commit()
    session.refresh(comment)
    return {
        "id": comment.id,
        "user_id": user.id,
        "author_name": user.name,
        "author_avatar": user.avatar_url,
        "body": comment.body,
        "mine": True,
        "created_at": comment.created_at.isoformat(),
    }


@router.delete("/comments/{comment_id}")
def delete_comment(comment_id: str, user: User = Depends(current_user), session: Session = Depends(get_session)):
    comment = session.get(ListingComment, comment_id)
    if not comment:
        raise HTTPException(404, "Comment not found")
    if comment.user_id != user.id and user.role not in ("moderator", "admin"):
        raise HTTPException(403, "Not allowed to delete this comment")
    session.delete(comment)
    session.commit()
    return {"deleted": True}


# ---------- Optional Neighbor Follows (block-aware) ----------


@router.post("/follows/{uid}")
def follow_user(uid: int, user: User = Depends(current_user), session: Session = Depends(get_session)):
    if uid == user.id:
        raise HTTPException(400, "Cannot follow yourself")
    target = session.get(User, uid)
    if not target or target.account_status != "active":
        raise HTTPException(404, "Member not found")
    if _is_blocked_pair(session, user.id, uid):
        raise HTTPException(403, "Interaction is blocked")
    existing = session.exec(
        select(UserFollow).where(UserFollow.follower_id == user.id, UserFollow.followed_id == uid)
    ).first()
    if not existing:
        session.add(UserFollow(follower_id=user.id, followed_id=uid))
        session.commit()
    cnt = session.exec(select(func.count(UserFollow.id)).where(UserFollow.followed_id == uid)).one()
    return {"following": True, "follower_count": int(cnt)}


@router.delete("/follows/{uid}")
def unfollow_user(uid: int, user: User = Depends(current_user), session: Session = Depends(get_session)):
    session.exec(
        delete(UserFollow).where(UserFollow.follower_id == user.id, UserFollow.followed_id == uid)
    )
    session.commit()
    cnt = session.exec(select(func.count(UserFollow.id)).where(UserFollow.followed_id == uid)).one()
    return {"following": False, "follower_count": int(cnt)}


@router.get("/follows")
def list_following(user: User = Depends(current_user), session: Session = Depends(get_session)):
    blocked = _blocked_ids(session, user.id)
    rows = session.exec(select(UserFollow).where(UserFollow.follower_id == user.id)).all()
    out = []
    for r in rows:
        if r.followed_id in blocked:
            continue
        target = session.get(User, r.followed_id)
        if target and target.account_status == "active":
            out.append(
                {
                    "id": target.id,
                    "name": target.name,
                    "avatar_url": target.avatar_url,
                    "city": target.city,
                    "neighborhood": target.neighborhood,
                }
            )
    return out


# ---------- Notifications & Preferences ----------


@router.get("/notifications/summary")
def notifications_summary(user: User = Depends(current_user), session: Session = Depends(get_session)):
    prefs = _get_or_create_prefs(session, user.id)
    pending_swaps = session.exec(
        select(func.count(Swap.id)).where(
            Swap.host_id == user.id, Swap.status.in_(["pending", "chain_proposed"])
        )
    ).one()
    my_listing_ids = [
        lst.id
        for lst in session.exec(select(CommunityListing).where(CommunityListing.owner_id == user.id)).all()
    ]
    pending_offers = (
        session.exec(
            select(func.count(CommunityOffer.id)).where(
                CommunityOffer.listing_id.in_(my_listing_ids),
                CommunityOffer.status == "pending",
            )
        ).one()
        if my_listing_ids
        else 0
    )
    unread_total = (int(pending_swaps) + int(pending_offers)) if prefs.offers_enabled else 0
    return {
        "unread_count": unread_total,
        "pending_swaps": int(pending_swaps),
        "pending_community_offers": int(pending_offers),
        "preferences": {
            "offers_enabled": prefs.offers_enabled,
            "messages_enabled": prefs.messages_enabled,
            "comments_enabled": prefs.comments_enabled,
            "community_updates": prefs.community_updates,
        },
        "last_read_at": prefs.last_read_at.isoformat(),
    }


@router.patch("/notifications/preferences")
def update_notification_preferences(
    body: NotificationPrefPatch, user: User = Depends(current_user), session: Session = Depends(get_session)
):
    prefs = _get_or_create_prefs(session, user.id)
    if body.offers_enabled is not None:
        prefs.offers_enabled = body.offers_enabled
    if body.messages_enabled is not None:
        prefs.messages_enabled = body.messages_enabled
    if body.comments_enabled is not None:
        prefs.comments_enabled = body.comments_enabled
    if body.community_updates is not None:
        prefs.community_updates = body.community_updates
    session.add(prefs)
    session.commit()
    session.refresh(prefs)
    return {
        "offers_enabled": prefs.offers_enabled,
        "messages_enabled": prefs.messages_enabled,
        "comments_enabled": prefs.comments_enabled,
        "community_updates": prefs.community_updates,
    }


@router.post("/notifications/mark-read")
def mark_notifications_read(user: User = Depends(current_user), session: Session = Depends(get_session)):
    prefs = _get_or_create_prefs(session, user.id)
    prefs.last_read_at = utcnow()
    session.add(prefs)
    session.commit()
    return {"ok": True, "last_read_at": prefs.last_read_at.isoformat()}


@router.get("/community/events")
def list_local_events(user: User = Depends(current_user)):
    """Disabled-by-default feature-flagged local events endpoint (never simulates live data)."""
    enabled = os.getenv("ENABLE_LOCAL_EVENTS", "0").strip().lower() in ("1", "true", "yes", "on")
    return {"enabled": enabled, "items": []}
