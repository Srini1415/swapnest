import os

from sqlmodel import Session, select

from .models import Offer, OfferStatus, Profile, SignalStatus, SignalType, VerificationSignal

SIGNAL_LABELS: dict[SignalType, dict[str, str]] = {
    SignalType.email_verified: {
        "label": "Email verified",
        "scope": "Confirms control of the account email address.",
    },
    SignalType.phone_verified: {
        "label": "Phone verified",
        "scope": "Confirms control of a phone number via OTP challenge.",
    },
    SignalType.linkedin_connected: {
        "label": "LinkedIn connected",
        "scope": "Confirms optional LinkedIn account connection via OIDC, not government ID.",
    },
    SignalType.identity_provider: {
        "label": "Identity provider check",
        "scope": "Optional third-party identity verification outcome; no raw ID stored.",
    },
}


def provider_configured(signal_type: SignalType) -> bool:
    if signal_type == SignalType.email_verified:
        return bool(os.getenv("SMTP_HOST"))
    if signal_type == SignalType.phone_verified:
        return bool(os.getenv("SMS_PROVIDER_KEY"))
    if signal_type == SignalType.linkedin_connected:
        return bool(os.getenv("LINKEDIN_CLIENT_ID") and os.getenv("LINKEDIN_CLIENT_SECRET"))
    if signal_type == SignalType.identity_provider:
        return bool(os.getenv("IDV_PROVIDER_KEY"))
    return False


def serialize_signals(session: Session, user_id: str, include_unconfigured: bool = False) -> list[dict]:
    rows = {
        s.signal_type: s
        for s in session.exec(select(VerificationSignal).where(VerificationSignal.user_id == user_id)).all()
    }
    result: list[dict] = []
    for sig_type in (
        SignalType.email_verified,
        SignalType.phone_verified,
        SignalType.linkedin_connected,
    ):
        row = rows.get(sig_type)
        meta = SIGNAL_LABELS[sig_type]
        configured = provider_configured(sig_type)
        if row:
            result.append(
                {
                    "signal_type": sig_type.value,
                    "label": meta["label"],
                    "scope": meta["scope"],
                    "status": row.status.value,
                    "issuer": row.issuer,
                    "verified_at": row.verified_at.isoformat() if row.verified_at else None,
                    "expires_at": row.expires_at.isoformat() if row.expires_at else None,
                    "provider_configured": configured,
                }
            )
        elif include_unconfigured:
            result.append(
                {
                    "signal_type": sig_type.value,
                    "label": meta["label"],
                    "scope": meta["scope"],
                    "status": "unavailable" if not configured else SignalStatus.pending.value,
                    "issuer": None,
                    "verified_at": None,
                    "expires_at": None,
                    "provider_configured": configured,
                }
            )
    return result


def completed_exchanges_count(session: Session, user_id: str) -> int:
    rows = session.exec(
        select(Offer).where(Offer.requester_id == user_id, Offer.status == OfferStatus.completed)
    ).all()
    return len(rows)


def profile_private(session: Session, user: Profile) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "avatar_url": user.avatar_url,
        "bio": user.bio,
        "city": user.city,
        "zip_code": user.zip_code,
        "neighborhood": user.neighborhood,
        "rounded_lat": user.rounded_lat,
        "rounded_lng": user.rounded_lng,
        "account_status": user.account_status.value,
        "role": user.role.value,
        "is_adult_confirmed": user.is_adult_confirmed,
        "consent_terms_version": user.consent_terms_version,
        "consent_privacy_version": user.consent_privacy_version,
        "accepted_terms_at": user.accepted_terms_at.isoformat() if user.accepted_terms_at else None,
        "member_since": user.created_at.isoformat(),
        "completed_exchanges_count": completed_exchanges_count(session, user.id),
        "verification_signals": serialize_signals(session, user.id, include_unconfigured=True),
    }


def profile_public(session: Session, user: Profile) -> dict:
    """Public profile: never exposes email, password hash, phone, or exact coordinates."""
    return {
        "id": user.id,
        "display_name": user.display_name,
        "avatar_url": user.avatar_url,
        "bio": user.bio,
        "city": user.city,
        "neighborhood": user.neighborhood,
        "member_since": user.created_at.isoformat(),
        "completed_exchanges_count": completed_exchanges_count(session, user.id),
        "verification_signals": serialize_signals(session, user.id, include_unconfigured=False),
    }
