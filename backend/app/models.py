from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid4())


class AccountStatus(str, Enum):
    active = "active"
    restricted = "restricted"
    suspended = "suspended"
    deleted = "deleted"


class UserRole(str, Enum):
    member = "member"
    moderator = "moderator"
    admin = "admin"


class SignalType(str, Enum):
    email_verified = "email_verified"
    phone_verified = "phone_verified"
    linkedin_connected = "linkedin_connected"
    identity_provider = "identity_provider"


class SignalStatus(str, Enum):
    pending = "pending"
    verified = "verified"
    revoked = "revoked"
    expired = "expired"


class ListingType(str, Enum):
    help_request = "help_request"
    help_offer = "help_offer"
    giveaway = "giveaway"
    swap = "swap"
    borrow = "borrow"
    lend = "lend"


class ModerationState(str, Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class ListingStatus(str, Enum):
    open = "open"
    partially_matched = "partially_matched"
    matched = "matched"
    completed = "completed"
    canceled = "canceled"
    expired = "expired"


class OfferStatus(str, Enum):
    pending = "pending"
    accepted = "accepted"
    declined = "declined"
    withdrawn = "withdrawn"
    completed = "completed"
    canceled = "canceled"


class ReportStatus(str, Enum):
    open = "open"
    in_review = "in_review"
    resolved = "resolved"
    dismissed = "dismissed"


class DeletionStatus(str, Enum):
    requested = "requested"
    processing = "processing"
    completed = "completed"
    canceled = "canceled"


class Profile(SQLModel, table=True):
    __tablename__ = "profiles"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    email: str = Field(index=True, unique=True, max_length=254)
    password_hash: str
    display_name: str = Field(max_length=80)
    avatar_url: str | None = Field(default=None, max_length=500)
    bio: str = Field(default="", max_length=400)
    city: str = Field(default="Charlotte, NC", index=True, max_length=80)
    zip_code: str = Field(default="", index=True, max_length=16)
    neighborhood: str = Field(default="", max_length=80)
    rounded_lat: float | None = Field(default=None)
    rounded_lng: float | None = Field(default=None)
    account_status: AccountStatus = Field(default=AccountStatus.active, index=True)
    role: UserRole = Field(default=UserRole.member)
    is_adult_confirmed: bool = Field(default=False)
    consent_terms_version: str = Field(default="2026-12-v1", max_length=32)
    consent_privacy_version: str = Field(default="2026-12-v1", max_length=32)
    accepted_terms_at: datetime | None = Field(default=None)
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class VerificationSignal(SQLModel, table=True):
    __tablename__ = "verification_signals"
    __table_args__ = (UniqueConstraint("user_id", "signal_type", name="uq_verification_user_signal"),)

    id: str = Field(default_factory=new_uuid, primary_key=True)
    user_id: str = Field(foreign_key="profiles.id", index=True)
    signal_type: SignalType = Field(index=True)
    status: SignalStatus = Field(default=SignalStatus.pending)
    issuer: str = Field(default="swapnest", max_length=80)
    provider_ref: str | None = Field(default=None, max_length=200)
    verified_at: datetime | None = Field(default=None)
    expires_at: datetime | None = Field(default=None)
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class Listing(SQLModel, table=True):
    __tablename__ = "listings"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    owner_id: str = Field(foreign_key="profiles.id", index=True)
    listing_type: ListingType = Field(index=True)
    category: str = Field(index=True, max_length=60)
    title: str = Field(max_length=140)
    description: str = Field(max_length=2000)
    city: str = Field(default="Charlotte, NC", index=True, max_length=80)
    zip_code: str = Field(default="", index=True, max_length=16)
    neighborhood: str = Field(default="", max_length=80)
    rounded_lat: float | None = Field(default=None)
    rounded_lng: float | None = Field(default=None)
    available_from: datetime | None = Field(default=None)
    available_until: datetime | None = Field(default=None)
    expires_at: datetime | None = Field(default=None, index=True)
    duration_minutes: int | None = Field(default=None)
    help_capacity: int = Field(default=1)
    offered_item: str | None = Field(default=None, max_length=160)
    desired_item: str | None = Field(default=None, max_length=160)
    moderation_state: ModerationState = Field(default=ModerationState.approved, index=True)
    lifecycle_status: ListingStatus = Field(default=ListingStatus.open, index=True)
    created_at: datetime = Field(default_factory=utcnow, index=True)
    updated_at: datetime = Field(default_factory=utcnow)


class ListingImage(SQLModel, table=True):
    __tablename__ = "listing_images"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    listing_id: str = Field(foreign_key="listings.id", index=True)
    object_path: str = Field(max_length=500)
    mime_type: str = Field(max_length=64)
    size_bytes: int
    moderation_state: ModerationState = Field(default=ModerationState.pending)
    created_at: datetime = Field(default_factory=utcnow)


class Offer(SQLModel, table=True):
    __tablename__ = "offers"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    listing_id: str = Field(foreign_key="listings.id", index=True)
    requester_id: str = Field(foreign_key="profiles.id", index=True)
    message: str = Field(default="", max_length=1000)
    proposed_schedule: str | None = Field(default=None, max_length=200)
    proposed_item: str | None = Field(default=None, max_length=160)
    status: OfferStatus = Field(default=OfferStatus.pending, index=True)
    accepted_at: datetime | None = Field(default=None)
    owner_confirmed_at: datetime | None = Field(default=None)
    requester_confirmed_at: datetime | None = Field(default=None)
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class Conversation(SQLModel, table=True):
    __tablename__ = "conversations"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    listing_id: str = Field(foreign_key="listings.id", index=True)
    offer_id: str | None = Field(default=None, foreign_key="offers.id", index=True)
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class ConversationParticipant(SQLModel, table=True):
    __tablename__ = "conversation_participants"
    __table_args__ = (UniqueConstraint("conversation_id", "user_id", name="uq_conv_participant"),)

    id: str = Field(default_factory=new_uuid, primary_key=True)
    conversation_id: str = Field(foreign_key="conversations.id", index=True)
    user_id: str = Field(foreign_key="profiles.id", index=True)
    created_at: datetime = Field(default_factory=utcnow)


class Message(SQLModel, table=True):
    __tablename__ = "messages"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    conversation_id: str = Field(foreign_key="conversations.id", index=True)
    sender_id: str = Field(foreign_key="profiles.id", index=True)
    body: str = Field(max_length=2000)
    moderation_state: ModerationState = Field(default=ModerationState.approved)
    created_at: datetime = Field(default_factory=utcnow, index=True)


class Review(SQLModel, table=True):
    __tablename__ = "reviews"
    __table_args__ = (UniqueConstraint("offer_id", "reviewer_id", name="uq_review_offer_reviewer"),)

    id: str = Field(default_factory=new_uuid, primary_key=True)
    offer_id: str = Field(foreign_key="offers.id", index=True)
    reviewer_id: str = Field(foreign_key="profiles.id", index=True)
    recipient_id: str = Field(foreign_key="profiles.id", index=True)
    rating: int = Field(ge=1, le=5)
    body: str = Field(default="", max_length=1000)
    created_at: datetime = Field(default_factory=utcnow)


class Report(SQLModel, table=True):
    __tablename__ = "reports"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    reporter_id: str = Field(foreign_key="profiles.id", index=True)
    resource_type: str = Field(max_length=40, index=True)
    resource_id: str = Field(max_length=64, index=True)
    reason: str = Field(max_length=120)
    details: str = Field(default="", max_length=1000)
    status: ReportStatus = Field(default=ReportStatus.open, index=True)
    assignee_id: str | None = Field(default=None, foreign_key="profiles.id")
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class Block(SQLModel, table=True):
    __tablename__ = "blocks"
    __table_args__ = (UniqueConstraint("blocker_id", "blocked_id", name="uq_block_pair"),)

    id: str = Field(default_factory=new_uuid, primary_key=True)
    blocker_id: str = Field(foreign_key="profiles.id", index=True)
    blocked_id: str = Field(foreign_key="profiles.id", index=True)
    created_at: datetime = Field(default_factory=utcnow)


class AuditEvent(SQLModel, table=True):
    __tablename__ = "audit_events"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    actor_id: str | None = Field(default=None, index=True)
    action: str = Field(max_length=80, index=True)
    target_type: str = Field(max_length=40)
    target_id: str = Field(max_length=64)
    metadata_json: str = Field(default="{}")
    created_at: datetime = Field(default_factory=utcnow, index=True)


class DeletionRequest(SQLModel, table=True):
    __tablename__ = "deletion_requests"

    id: str = Field(default_factory=new_uuid, primary_key=True)
    user_id: str = Field(foreign_key="profiles.id", index=True)
    status: DeletionStatus = Field(default=DeletionStatus.requested, index=True)
    reason: str = Field(default="", max_length=500)
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)
