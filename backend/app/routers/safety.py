import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, or_
from sqlmodel import Session, select

from ..db import get_session
from ..models import (
    AuditEvent,
    CommunityListing,
    CommunityReport,
    User,
    UserBlock,
    UserFollow,
    utcnow,
)
from ..schemas import CommunityReportIn, ModerationActionIn
from ..security import current_user, require_moderator

router = APIRouter(tags=["safety"])


@router.get("/blocks")
def list_blocks(user: User = Depends(current_user), session: Session = Depends(get_session)):
    rows = session.exec(select(UserBlock).where(UserBlock.blocker_id == user.id)).all()
    out = []
    for r in rows:
        target = session.get(User, r.blocked_id)
        out.append(
            {
                "id": r.id,
                "blocked_id": r.blocked_id,
                "blocked_name": target.name if target else "Member",
                "created_at": r.created_at.isoformat(),
            }
        )
    return out


@router.post("/blocks/{target_id}", status_code=201)
def block_user(target_id: int, user: User = Depends(current_user), session: Session = Depends(get_session)):
    if target_id == user.id:
        raise HTTPException(400, "Cannot block yourself")
    if not session.get(User, target_id):
        raise HTTPException(404, "User not found")
    existing = session.exec(
        select(UserBlock).where(UserBlock.blocker_id == user.id, UserBlock.blocked_id == target_id)
    ).first()
    if existing:
        return {"blocked_id": target_id, "status": "blocked"}
    blk = UserBlock(blocker_id=user.id, blocked_id=target_id)
    session.add(blk)
    session.exec(
        delete(UserFollow).where(
            or_(
                (UserFollow.follower_id == user.id) & (UserFollow.followed_id == target_id),
                (UserFollow.follower_id == target_id) & (UserFollow.followed_id == user.id),
            )
        )
    )
    session.add(
        AuditEvent(
            actor_id=user.id,
            action="safety.user_blocked",
            target_type="user",
            target_id=str(target_id),
        )
    )
    session.commit()
    return {"blocked_id": target_id, "status": "blocked"}


@router.delete("/blocks/{target_id}")
def unblock_user(target_id: int, user: User = Depends(current_user), session: Session = Depends(get_session)):
    blk = session.exec(
        select(UserBlock).where(UserBlock.blocker_id == user.id, UserBlock.blocked_id == target_id)
    ).first()
    if not blk:
        raise HTTPException(404, "Block not found")
    session.delete(blk)
    session.commit()
    return {"blocked_id": target_id, "status": "unblocked"}


@router.post("/reports", status_code=201)
def create_report(
    body: CommunityReportIn,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    rep = CommunityReport(
        reporter_id=user.id,
        resource_type=body.resource_type,
        resource_id=body.resource_id,
        reason=body.reason.strip(),
        details=body.details.strip(),
    )
    session.add(rep)
    session.add(
        AuditEvent(
            actor_id=user.id,
            action="safety.report_created",
            target_type=body.resource_type,
            target_id=body.resource_id,
            metadata_json=json.dumps({"reason": rep.reason}),
        )
    )
    session.commit()
    session.refresh(rep)
    return {
        "id": rep.id,
        "resource_type": rep.resource_type,
        "resource_id": rep.resource_id,
        "reason": rep.reason,
        "status": rep.status,
        "created_at": rep.created_at.isoformat(),
    }


@router.get("/admin/reports")
def admin_list_reports(
    mod: User = Depends(require_moderator),
    session: Session = Depends(get_session),
):
    rows = session.exec(select(CommunityReport).order_by(CommunityReport.created_at.desc())).all()
    return [
        {
            "id": r.id,
            "reporter_id": r.reporter_id,
            "resource_type": r.resource_type,
            "resource_id": r.resource_id,
            "reason": r.reason,
            "details": r.details,
            "status": r.status,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/admin/reports/{report_id}")
def admin_resolve_report(
    report_id: str,
    body: ModerationActionIn,
    mod: User = Depends(require_moderator),
    session: Session = Depends(get_session),
):
    rep = session.get(CommunityReport, report_id)
    if not rep:
        raise HTTPException(404, "Report not found")
    if body.state not in ("resolved", "dismissed"):
        raise HTTPException(400, "State must be resolved or dismissed")
    rep.status = body.state
    rep.assignee_id = mod.id
    rep.updated_at = utcnow()
    session.add(rep)
    session.add(
        AuditEvent(
            actor_id=mod.id,
            action="moderation.report_updated",
            target_type="community_report",
            target_id=rep.id,
            metadata_json=json.dumps({"state": body.state}),
        )
    )
    session.commit()
    return {"id": rep.id, "status": rep.status}


@router.post("/admin/listings/{listing_id}/moderate")
def admin_moderate_listing(
    listing_id: str,
    body: ModerationActionIn,
    mod: User = Depends(require_moderator),
    session: Session = Depends(get_session),
):
    listing = session.get(CommunityListing, listing_id)
    if not listing:
        raise HTTPException(404, "Listing not found")
    if body.state not in ("approved", "rejected"):
        raise HTTPException(400, "State must be approved or rejected")
    listing.moderation_state = body.state
    listing.updated_at = utcnow()
    session.add(listing)
    session.add(
        AuditEvent(
            actor_id=mod.id,
            action="moderation.listing_updated",
            target_type="community_listing",
            target_id=listing.id,
            metadata_json=json.dumps({"state": body.state}),
        )
    )
    session.commit()
    return {"id": listing.id, "moderation_state": listing.moderation_state}


@router.post("/admin/users/{target_id}/status")
def admin_set_user_status(
    target_id: int,
    body: ModerationActionIn,
    mod: User = Depends(require_moderator),
    session: Session = Depends(get_session),
):
    target = session.get(User, target_id)
    if not target:
        raise HTTPException(404, "User not found")
    if body.state not in ("active", "restricted", "suspended"):
        raise HTTPException(400, "State must be active, restricted, or suspended")
    target.account_status = body.state
    if body.state == "suspended":
        target.token_version += 1
    session.add(target)
    session.add(
        AuditEvent(
            actor_id=mod.id,
            action="moderation.user_status_updated",
            target_type="user",
            target_id=str(target.id),
            metadata_json=json.dumps({"status": body.state}),
        )
    )
    session.commit()
    return {"id": target.id, "account_status": target.account_status}


@router.get("/admin/audit-events")
def admin_audit_events(
    mod: User = Depends(require_moderator),
    session: Session = Depends(get_session),
):
    rows = session.exec(select(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(100)).all()
    return [
        {
            "id": e.id,
            "actor_id": e.actor_id,
            "action": e.action,
            "target_type": e.target_type,
            "target_id": e.target_id,
            "created_at": e.created_at.isoformat(),
        }
        for e in rows
    ]
