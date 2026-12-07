from datetime import date
from typing import Optional

from pydantic import BaseModel, Field


class SignupIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=3, max_length=200)
    password: str = Field(min_length=8, max_length=200)
    city: str = ""
    accept_terms: bool = False


class LoginIn(BaseModel):
    email: str
    password: str


class ProfileIn(BaseModel):
    name: Optional[str] = None
    bio: Optional[str] = None
    city: Optional[str] = None
    avatar_url: Optional[str] = None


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
    bedrooms: Optional[int] = None
    bathrooms: Optional[int] = None
    sleeps: Optional[int] = None
    credits_per_night: Optional[int] = None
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
