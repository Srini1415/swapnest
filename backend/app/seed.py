from sqlmodel import Session, select

from .db import engine
from .models import Profile, SignalStatus, SignalType, VerificationSignal, utcnow
from .policies import PRIVACY_VERSION, TERMS_VERSION
from .security import hash_password

# Fictional development-only Charlotte pilot accounts. Never enable in production.
DEV_SEED_PROFILES = [
    {
        "display_name": "Srini [DEV SAMPLE]",
        "email": "srini@example.com",
        "password": "password123",
        "city": "Charlotte, NC",
        "zip_code": "28203",
        "neighborhood": "South End",
        "bio": "Development sample account for Charlotte pilot testing.",
        "rounded_lat": 35.21,
        "rounded_lng": -80.86,
    },
    {
        "display_name": "Maya [DEV SAMPLE]",
        "email": "maya@example.com",
        "password": "password123",
        "city": "Charlotte, NC",
        "zip_code": "28205",
        "neighborhood": "Plaza Midwood",
        "bio": "Development sample neighbor who lends tools and swaps books.",
        "rounded_lat": 35.22,
        "rounded_lng": -80.81,
    },
]


def seed_if_empty() -> None:
    with Session(engine) as session:
        if session.exec(select(Profile)).first():
            return
        now = utcnow()
        for item in DEV_SEED_PROFILES:
            user = Profile(
                display_name=item["display_name"],
                email=item["email"],
                password_hash=hash_password(item["password"]),
                city=item["city"],
                zip_code=item["zip_code"],
                neighborhood=item["neighborhood"],
                bio=item["bio"],
                rounded_lat=item["rounded_lat"],
                rounded_lng=item["rounded_lng"],
                is_adult_confirmed=True,
                consent_terms_version=TERMS_VERSION,
                consent_privacy_version=PRIVACY_VERSION,
                accepted_terms_at=now,
            )
            session.add(user)
            session.flush()
            session.add(
                VerificationSignal(
                    user_id=user.id,
                    signal_type=SignalType.email_verified,
                    status=SignalStatus.pending,
                    issuer="dev-seed",
                )
            )
        session.commit()
