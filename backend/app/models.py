import json
from datetime import date, datetime, timezone
from typing import Optional
from uuid import uuid4

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid4())


STARTING_CREDITS = 300


# ---------- Core User & Home-Exchange Models (preserved) ----------


class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    email: str = Field(index=True, unique=True)
    password_hash: str
    bio: str = ""
    avatar_url: str = ""
    city: str = ""
    zip_code: str = ""
    neighborhood: str = ""
    rounded_lat: Optional[float] = None
    rounded_lng: Optional[float] = None
    credits: int = STARTING_CREDITS
    verified: bool = False
    account_status: str = Field(default="active", index=True)  # active, restricted, suspended, deleted
    role: str = Field(default="member")  # member, moderator, admin
    token_version: int = Field(default=1)
    is_adult_confirmed: bool = Field(default=True)
    consent_terms_version: str = Field(default="2026-12-v1")
    accepted_terms_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=utcnow)


class Home(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    owner_id: int = Field(foreign_key="user.id", index=True)
    title: str
    description: str = ""
    city: str = Field(index=True)
    state: str = ""
    bedrooms: int = 1
    bathrooms: int = 1
    sleeps: int = 2
    credits_per_night: int = 40
    photos_json: str = "[]"
    amenities_json: str = "[]"
    house_rules_json: str = "{}"
    house_rules_note: str = ""
    car_included: bool = False
    pet_care: bool = False
    insured: bool = False
    active: bool = True
    created_at: datetime = Field(default_factory=utcnow)

    @property
    def photos(self) -> list[str]:
        return json.loads(self.photos_json or "[]")

    @property
    def amenities(self) -> list[str]:
        return json.loads(self.amenities_json or "[]")

    @property
    def house_rules(self) -> dict:
        return json.loads(self.house_rules_json or "{}")


class Availability(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    home_id: int = Field(foreign_key="home.id", index=True)
    start: date
    end: date
    min_nights: int = 2


class Wish(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    city: str
    nights: int = 5
    earliest: date
    latest: date


class Swap(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    guest_id: int = Field(foreign_key="user.id", index=True)
    host_id: int = Field(foreign_key="user.id", index=True)
    home_id: int = Field(foreign_key="home.id")
    start: date
    end: date
    nights: int
    credits: int
    status: str = "pending"
    note: str = ""
    chain_id: Optional[str] = Field(default=None, index=True)
    guest_signed: bool = False
    host_signed: bool = False
    checkin_done: bool = False
    checkout_done: bool = False
    cancelled_by: Optional[int] = None
    refund: int = 0
    created_at: datetime = Field(default_factory=utcnow)


class Message(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    swap_id: int = Field(foreign_key="swap.id", index=True)
    sender_id: int = Field(foreign_key="user.id")
    body: str
    created_at: datetime = Field(default_factory=utcnow)


class Review(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    swap_id: int = Field(foreign_key="swap.id", index=True)
    author_id: int = Field(foreign_key="user.id")
    target_user_id: int = Field(foreign_key="user.id", index=True)
    home_id: Optional[int] = Field(default=None, foreign_key="home.id", index=True)
    rating: int
    body: str = ""
    created_at: datetime = Field(default_factory=utcnow)


class Circle(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    description: str = ""
    private: bool = False
    join_code: str = ""
    created_by: int = Field(foreign_key="user.id")


class CircleMember(SQLModel, table=True):
    circle_id: int = Field(foreign_key="circle.id", primary_key=True)
    user_id: int = Field(foreign_key="user.id", primary_key=True)


class CreditTxn(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    amount: int
    reason: str
    swap_id: Optional[int] = None
    created_at: datetime = Field(default_factory=utcnow)


class Report(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    swap_id: int = Field(foreign_key="swap.id", index=True)
    reporter_id: int = Field(foreign_key="user.id")
    kind: str
    description: str
    amount_claimed: int = 0
    status: str = "open"
    created_at: datetime = Field(default_factory=utcnow)


# ---------- Free Community Marketplace & Safety Models ----------


class CommunityListing(SQLModel, table=True):
    __tablename__ = "community_listings"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    owner_id: int = Field(foreign_key="user.id", index=True)
    listing_type: str = Field(index=True)  # help_request, help_offer, giveaway, swap, borrow, lend
    category: str = Field(default="general", index=True)
    title: str
    description: str
    city: str = Field(default="Charlotte, NC", index=True)
    zip_code: str = Field(default="", index=True)
    neighborhood: str = Field(default="")
    rounded_lat: Optional[float] = None
    rounded_lng: Optional[float] = None
    schedule_note: str = ""
    duration_minutes: Optional[int] = None
    help_capacity: int = Field(default=1)
    offered_item: Optional[str] = None
    desired_item: Optional[str] = None
    photos_json: str = "[]"
    moderation_state: str = Field(default="approved", index=True)  # pending, approved, rejected
    lifecycle_status: str = Field(default="open", index=True)  # open, partially_matched, matched, completed, canceled
    idempotency_key: Optional[str] = Field(default=None, index=True)
    created_at: datetime = Field(default_factory=utcnow, index=True)
    updated_at: datetime = Field(default_factory=utcnow)

    @property
    def photos(self) -> list[str]:
        return json.loads(self.photos_json or "[]")


class CommunityOffer(SQLModel, table=True):
    __tablename__ = "community_offers"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    listing_id: str = Field(foreign_key="community_listings.id", index=True)
    requester_id: int = Field(foreign_key="user.id", index=True)
    message: str = ""
    proposed_schedule: Optional[str] = None
    proposed_item: Optional[str] = None
    status: str = Field(default="pending", index=True)  # pending, accepted, declined, withdrawn, completed, canceled
    accepted_at: Optional[datetime] = None
    owner_confirmed_at: Optional[datetime] = None
    requester_confirmed_at: Optional[datetime] = None
    returned_at: Optional[datetime] = None
    idempotency_key: Optional[str] = Field(default=None, index=True)
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class CommunityMessage(SQLModel, table=True):
    __tablename__ = "community_messages"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    offer_id: str = Field(foreign_key="community_offers.id", index=True)
    sender_id: int = Field(foreign_key="user.id", index=True)
    body: str
    created_at: datetime = Field(default_factory=utcnow, index=True)


class CommunityReview(SQLModel, table=True):
    __tablename__ = "community_reviews"
    __table_args__ = (UniqueConstraint("offer_id", "reviewer_id", name="uq_comm_review_offer_reviewer"),)

    id: str = Field(default_factory=new_uuid, primary_key=True)
    offer_id: str = Field(foreign_key="community_offers.id", index=True)
    reviewer_id: int = Field(foreign_key="user.id", index=True)
    recipient_id: int = Field(foreign_key="user.id", index=True)
    rating: int = Field(ge=1, le=5)
    body: str = ""
    created_at: datetime = Field(default_factory=utcnow)


class MediaObject(SQLModel, table=True):
    __tablename__ = "media_objects"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    owner_id: int = Field(foreign_key="user.id", index=True)
    scope: str = "general"
    object_path: str = Field(unique=True, index=True)
    mime_type: str
    size_bytes: int
    created_at: datetime = Field(default_factory=utcnow)


class VerificationSignal(SQLModel, table=True):
    __tablename__ = "verification_signals"
    __table_args__ = (UniqueConstraint("user_id", "signal_type", name="uq_verification_user_signal"),)

    id: str = Field(default_factory=new_uuid, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    signal_type: str = Field(index=True)  # email_verified, phone_verified, linkedin_connected
    status: str = Field(default="pending")  # pending, verified, revoked, expired
    issuer: str = Field(default="swapnest")
    verified_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=utcnow)


class UserBlock(SQLModel, table=True):
    __tablename__ = "user_blocks"
    __table_args__ = (UniqueConstraint("blocker_id", "blocked_id", name="uq_user_block_pair"),)

    id: str = Field(default_factory=new_uuid, primary_key=True)
    blocker_id: int = Field(foreign_key="user.id", index=True)
    blocked_id: int = Field(foreign_key="user.id", index=True)
    created_at: datetime = Field(default_factory=utcnow)


class CommunityReport(SQLModel, table=True):
    __tablename__ = "community_reports"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    reporter_id: int = Field(foreign_key="user.id", index=True)
    resource_type: str = Field(index=True)  # listing, user, message, offer
    resource_id: str = Field(index=True)
    reason: str
    details: str = ""
    status: str = Field(default="open", index=True)  # open, resolved, dismissed
    assignee_id: Optional[int] = Field(default=None, foreign_key="user.id")
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class AuditEvent(SQLModel, table=True):
    __tablename__ = "audit_events"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    actor_id: Optional[int] = Field(default=None, index=True)
    action: str = Field(index=True)
    target_type: str
    target_id: str
    metadata_json: str = "{}"
    created_at: datetime = Field(default_factory=utcnow, index=True)


class DeletionRequest(SQLModel, table=True):
    __tablename__ = "deletion_requests"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    status: str = Field(default="requested", index=True)  # requested, processing, completed
    reason: str = ""
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class AuthToken(SQLModel, table=True):
    __tablename__ = "auth_tokens"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    token_hash: str = Field(unique=True, index=True)
    purpose: str = Field(index=True)  # email_verify, password_reset
    expires_at: datetime
    used_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=utcnow)


class SavedItem(SQLModel, table=True):
    __tablename__ = "saved_items"
    __table_args__ = (UniqueConstraint("user_id", "target_type", "target_id", name="uq_saved_item"),)

    id: str = Field(default_factory=new_uuid, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    target_type: str = Field(index=True)  # community, home
    target_id: str = Field(index=True)
    created_at: datetime = Field(default_factory=utcnow)


class ListingLike(SQLModel, table=True):
    __tablename__ = "listing_likes"
    __table_args__ = (UniqueConstraint("user_id", "target_type", "target_id", name="uq_listing_like"),)

    id: str = Field(default_factory=new_uuid, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    target_type: str = Field(index=True)  # community, home
    target_id: str = Field(index=True)
    created_at: datetime = Field(default_factory=utcnow)


class ListingComment(SQLModel, table=True):
    __tablename__ = "listing_comments"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    target_type: str = Field(index=True)  # community, home
    target_id: str = Field(index=True)
    body: str
    created_at: datetime = Field(default_factory=utcnow, index=True)


class UserFollow(SQLModel, table=True):
    __tablename__ = "user_follows"
    __table_args__ = (UniqueConstraint("follower_id", "followed_id", name="uq_user_follow"),)

    id: str = Field(default_factory=new_uuid, primary_key=True)
    follower_id: int = Field(foreign_key="user.id", index=True)
    followed_id: int = Field(foreign_key="user.id", index=True)
    created_at: datetime = Field(default_factory=utcnow)


class NotificationPref(SQLModel, table=True):
    __tablename__ = "notification_prefs"

    user_id: int = Field(foreign_key="user.id", primary_key=True)
    offers_enabled: bool = Field(default=True)
    messages_enabled: bool = Field(default=True)
    comments_enabled: bool = Field(default=True)
    community_updates: bool = Field(default=True)
    last_read_at: datetime = Field(default_factory=utcnow)


# ---------- Real-Time Private Chat, WebRTC Calls & Worldwide Community Groups ----------


class DirectConversation(SQLModel, table=True):
    __tablename__ = "direct_conversations"
    __table_args__ = (UniqueConstraint("participant_a_id", "participant_b_id", name="uq_dm_pair"),)

    id: str = Field(default_factory=new_uuid, primary_key=True)
    participant_a_id: int = Field(foreign_key="user.id", index=True)
    participant_b_id: int = Field(foreign_key="user.id", index=True)
    requested_by_id: int = Field(foreign_key="user.id")
    status: str = Field(default="pending", index=True)  # pending, accepted, declined
    archived_by_a: bool = Field(default=False)
    archived_by_b: bool = Field(default=False)
    muted_by_a: bool = Field(default=False)
    muted_by_b: bool = Field(default=False)
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow, index=True)


class DirectMessage(SQLModel, table=True):
    __tablename__ = "direct_messages"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    conversation_id: str = Field(foreign_key="direct_conversations.id", index=True)
    sender_id: int = Field(foreign_key="user.id", index=True)
    body: str
    media_url: str = ""
    reply_to_id: Optional[str] = None
    reactions_json: str = "{}"
    delivered_at: Optional[datetime] = None
    read_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=utcnow, index=True)


class CallSession(SQLModel, table=True):
    __tablename__ = "call_sessions"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    conversation_id: str = Field(foreign_key="direct_conversations.id", index=True)
    caller_id: int = Field(foreign_key="user.id", index=True)
    callee_id: int = Field(foreign_key="user.id", index=True)
    call_type: str = Field(default="voice")  # voice, video
    status: str = Field(default="ringing", index=True)  # ringing, active, ended, missed, declined
    started_at: datetime = Field(default_factory=utcnow)
    ended_at: Optional[datetime] = None
    duration_sec: int = Field(default=0)


class ScheduledCall(SQLModel, table=True):
    __tablename__ = "scheduled_calls"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    conversation_id: str = Field(foreign_key="direct_conversations.id", index=True)
    proposer_id: int = Field(foreign_key="user.id", index=True)
    invitee_id: int = Field(foreign_key="user.id", index=True)
    call_type: str = Field(default="video")  # voice, video
    scheduled_for_utc: datetime = Field(index=True)
    proposer_tz: str = Field(default="UTC")
    status: str = Field(default="proposed", index=True)  # proposed, accepted, declined, rescheduled, cancelled
    note: str = ""
    created_at: datetime = Field(default_factory=utcnow)


class CommunityGroup(SQLModel, table=True):
    __tablename__ = "community_groups"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    creator_id: int = Field(foreign_key="user.id", index=True)
    name: str
    description: str = ""
    category: str = Field(index=True)
    city: str = Field(index=True)
    country: str = ""
    language: str = Field(default="English", index=True)
    platform: str = Field(default="swapnest", index=True)  # swapnest, whatsapp, facebook, telegram
    invite_url: str = ""
    organizer_authorized: bool = Field(default=True)
    member_count: int = Field(default=1)
    created_at: datetime = Field(default_factory=utcnow)


class CommunityGroupMember(SQLModel, table=True):
    __tablename__ = "community_group_members"
    __table_args__ = (UniqueConstraint("group_id", "user_id", name="uq_group_member"),)

    id: str = Field(default_factory=new_uuid, primary_key=True)
    group_id: str = Field(foreign_key="community_groups.id", index=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    role: str = Field(default="member")  # admin, member
    joined_at: datetime = Field(default_factory=utcnow)


class UserPresencePref(SQLModel, table=True):
    __tablename__ = "user_presence_prefs"

    user_id: int = Field(foreign_key="user.id", primary_key=True)
    show_online_status: bool = Field(default=True)
    interests_json: str = "[]"
    preferred_destinations_json: str = "[]"
    flexible_dates: bool = Field(default=True)
    updated_at: datetime = Field(default_factory=utcnow)


