"""Credit and cancellation rules. Mirrored in mobile/src/lib/policies.ts."""

from datetime import date

FULL_REFUND_DAYS = 14
HALF_REFUND_DAYS = 7
HOST_CANCEL_PENALTY = 25


def guest_refund(credits: int, start: date, today: date | None = None) -> int:
    days = (start - (today or date.today())).days
    if days >= FULL_REFUND_DAYS:
        return credits
    if days >= HALF_REFUND_DAYS:
        return credits // 2
    return 0
