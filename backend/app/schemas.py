from datetime import date
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


# ---------- Auth & Profile ----------


class SignupIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=3, max_length=200)
    password: str = Field(min_length=8, max_length=200)
    city: str = ""
    zip_code: str = Field(default="", max_length=16)
    neighborhood: str = Field(default="", max_length=80)
    accept_terms: bool = False
    is_adult: bool = True


class LoginIn(BaseModel):
    email: str
    password: str


class ProfileIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Optional[str] = Field(default=None, min_length=1, max_length=80)
    bio: Optional[str] = Field(default=None, max_length=400)
    city: Optional[str] = Field(default=None, max_length=80)
    zip_code: Optional[str] = Field(default=None, max_length=16)
    neighborhood: Optional[str] = Field(default=None, max_length=80)
    avatar_url: Optional[str] = Field(default=None, max_length=500)
    rounded_lat: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    rounded_lng: Optional[float] = Field(default=None, ge=-180.0, le=180.0)


class DeletionRequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(default="", max_length=500)
    confirm_password: Optional[str] = None


class TokenConfirmIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=16, max_length=256)


class PasswordResetRequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=200)


class PasswordResetConfirmIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=8, max_length=200)


# ---------- Home-Exchange Schemas (preserved) ----------


class AvailabilityIn(BaseModel):
    start: date
    end: date
    min_nights: int = Field(default=2, ge=1, le=60)


class HouseRules(BaseModel):
    smoking: bool = False
    pets: bool = False
    parties: bool = False
    children: bool = True
    quiet_hours: str = "10pm - 7am"
    max_guests: Optional[int] = None


class HomeIn(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    description: str = ""
    city: str = Field(min_length=2)
    state: str = ""
    bedrooms: int = Field(default=1, ge=0, le=20)
    bathrooms: int = Field(default=1, ge=0, le=20)
    sleeps: int = Field(default=2, ge=1, le=30)
    credits_per_night: int = Field(default=40, ge=10, le=500)
    photos: list[str] = []
    amenities: list[str] = []
    house_rules: HouseRules = HouseRules()
    house_rules_note: str = ""
    car_included: bool = False
    pet_care: bool = False
    insured: bool = False
    availability: list[AvailabilityIn] = []


class HomePatch(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    bedrooms: Optional[int] = Field(default=None, ge=0, le=20)
    bathrooms: Optional[int] = Field(default=None, ge=0, le=20)
    sleeps: Optional[int] = Field(default=None, ge=1, le=30)
    credits_per_night: Optional[int] = Field(default=None, ge=10, le=500)
    photos: Optional[list[str]] = None
    amenities: Optional[list[str]] = None
    house_rules: Optional[HouseRules] = None
    house_rules_note: Optional[str] = None
    car_included: Optional[bool] = None
    pet_care: Optional[bool] = None
    insured: Optional[bool] = None
    active: Optional[bool] = None


class WishIn(BaseModel):
    city: str = Field(min_length=2)
    nights: int = Field(default=5, ge=1, le=60)
    earliest: date
    latest: date


class SwapIn(BaseModel):
    home_id: int
    start: date
    end: date
    note: str = ""
    accept_rules: bool = False


class ChainStepIn(BaseModel):
    home_id: int
    guest_id: int
    start: date
    end: date


class ChainProposeIn(BaseModel):
    steps: list[ChainStepIn]
    note: str = ""


class MessageIn(BaseModel):
    body: str = Field(min_length=1, max_length=4000)


class ReviewIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    body: str = ""


class ReportIn(BaseModel):
    kind: str = Field(pattern="^(damage|cleanliness|safety|no_show|other)$")
    description: str = Field(min_length=5)
    amount_claimed: int = Field(default=0, ge=0)


class CircleIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    description: str = ""
    private: bool = False


class JoinCircleIn(BaseModel):
    join_code: str = ""


# ---------- Free Community Marketplace & Safety Schemas ----------


class CommunityListingIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    listing_type: str = Field(pattern="^(help_request|help_offer|giveaway|swap|borrow|lend)$")
    category: str = Field(default="general", min_length=2, max_length=60)
    title: str = Field(min_length=3, max_length=140)
    description: str = Field(min_length=5, max_length=2000)
    city: str = Field(default="Charlotte, NC", min_length=2, max_length=80)
    zip_code: str = Field(default="", max_length=16)
    neighborhood: str = Field(default="", max_length=80)
    rounded_lat: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    rounded_lng: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    schedule_note: str = Field(default="", max_length=200)
    duration_minutes: Optional[int] = Field(default=None, ge=5, le=1440)
    help_capacity: int = Field(default=1, ge=1, le=20)
    offered_item: Optional[str] = Field(default=None, max_length=160)
    desired_item: Optional[str] = Field(default=None, max_length=160)
    photos: list[str] = Field(default_factory=list, max_length=5)
    idempotency_key: Optional[str] = Field(default=None, max_length=64)


class CommunityListingPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, min_length=3, max_length=140)
    description: Optional[str] = Field(default=None, min_length=5, max_length=2000)
    neighborhood: Optional[str] = Field(default=None, max_length=80)
    schedule_note: Optional[str] = Field(default=None, max_length=200)
    lifecycle_status: Optional[str] = Field(default=None, pattern="^(open|canceled)$")


class CommunityOfferIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(default="", max_length=1000)
    proposed_schedule: Optional[str] = Field(default=None, max_length=200)
    proposed_item: Optional[str] = Field(default=None, max_length=160)
    idempotency_key: Optional[str] = Field(default=None, max_length=64)


class CommunityReportIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resource_type: str = Field(pattern="^(listing|user|message|offer)$")
    resource_id: str = Field(min_length=1, max_length=64)
    reason: str = Field(min_length=3, max_length=120)
    details: str = Field(default="", max_length=1000)


class ModerationActionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state: str = Field(pattern="^(approved|rejected|resolved|dismissed|active|restricted|suspended)$")


class TargetRefIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_type: str = Field(pattern="^(community|home)$")
    target_id: str = Field(min_length=1, max_length=64)


class CommentIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_type: str = Field(pattern="^(community|home)$")
    target_id: str = Field(min_length=1, max_length=64)
    body: str = Field(min_length=1, max_length=1000)


class NotificationPrefPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    offers_enabled: Optional[bool] = None
    messages_enabled: Optional[bool] = None
    comments_enabled: Optional[bool] = None
    community_updates: Optional[bool] = None
