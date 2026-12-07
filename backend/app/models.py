import json
from datetime import date, datetime, timezone
from typing import Optional

from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


STARTING_CREDITS = 300


class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    email: str = Field(index=True, unique=True)
    password_hash: str
    bio: str = ""
    avatar_url: str = ""
    city: str = ""
    credits: int = STARTING_CREDITS
    verified: bool = False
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
    status: str = "pending"  # pending, accepted, declined, cancelled, completed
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
    kind: str  # damage, cleanliness, safety, no_show, other
    description: str
    amount_claimed: int = 0
    status: str = "open"  # open, resolved
    created_at: datetime = Field(default_factory=utcnow)
