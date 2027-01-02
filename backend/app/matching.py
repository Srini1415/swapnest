"""Flexible-date search and multi-member swap chains."""

from dataclasses import dataclass
from datetime import date, timedelta

from sqlmodel import Session, select

from .models import Availability, CircleMember, Home, Swap, User, Wish

MAX_CHAIN = 4


def _busy(session: Session, home_id: int) -> list[tuple[date, date]]:
    rows = session.exec(
        select(Swap).where(Swap.home_id == home_id, Swap.status == "accepted")
    ).all()
    return [(s.start, s.end) for s in rows]


def _overlaps(a: tuple[date, date], b: tuple[date, date]) -> bool:
    return a[0] < b[1] and b[0] < a[1]


def fit(
    avail: Availability, nights: int, earliest: date, latest: date, busy: list[tuple[date, date]]
) -> tuple[date, date] | None:
    """First check-in/check-out pair of `nights` inside both the window and the availability."""
    if nights < avail.min_nights:
        return None
    start = max(avail.start, earliest, date.today())
    last_out = min(avail.end, latest)
    while start + timedelta(days=nights) <= last_out:
        stay = (start, start + timedelta(days=nights))
        if not any(_overlaps(stay, b) for b in busy):
            return stay
        start += timedelta(days=1)
    return None


def is_available(session: Session, home_id: int, start: date, end: date) -> bool:
    nights = (end - start).days
    busy = _busy(session, home_id)
    for a in session.exec(select(Availability).where(Availability.home_id == home_id)).all():
        if a.start <= start and end <= a.end and nights >= a.min_nights:
            return not any(_overlaps((start, end), b) for b in busy)
    return False


def first_fit(session: Session, home: Home, nights: int | None, earliest: date, latest: date) -> tuple[date, date] | None:
    busy = _busy(session, home.id)
    best = None
    for a in session.exec(select(Availability).where(Availability.home_id == home.id)).all():
        stay = fit(a, nights if nights is not None else a.min_nights, earliest, latest, busy)
        if stay and (best is None or stay[0] < best[0]):
            best = stay
    return best


_US_STATE_NAMES: dict[str, str] = {
    "al": "alabama", "ak": "alaska", "az": "arizona", "ar": "arkansas", "ca": "california",
    "co": "colorado", "ct": "connecticut", "de": "delaware", "dc": "district of columbia",
    "fl": "florida", "ga": "georgia", "hi": "hawaii", "id": "idaho", "il": "illinois",
    "in": "indiana", "ia": "iowa", "ks": "kansas", "ky": "kentucky", "la": "louisiana",
    "me": "maine", "md": "maryland", "ma": "massachusetts", "mi": "michigan", "mn": "minnesota",
    "ms": "mississippi", "mo": "missouri", "mt": "montana", "ne": "nebraska", "nv": "nevada",
    "nh": "new hampshire", "nj": "new jersey", "nm": "new mexico", "ny": "new york",
    "nc": "north carolina", "nd": "north dakota", "oh": "ohio", "ok": "oklahoma", "or": "oregon",
    "pa": "pennsylvania", "ri": "rhode island", "sc": "south carolina", "sd": "south dakota",
    "tn": "tennessee", "tx": "texas", "ut": "utah", "vt": "vermont", "va": "virginia",
    "wa": "washington", "wv": "west virginia", "wi": "wisconsin", "wy": "wyoming",
}


def _norm_region(raw: str) -> str:
    cleaned = " ".join(raw.strip().lower().split())
    return _US_STATE_NAMES.get(cleaned, cleaned)


def city_matches(listing_city: str, query_city: str, listing_state: str = "") -> bool:
    """Match 'Charlotte, NC' against 'Charlotte', 'Charlotte, NC, USA', or 'Charlotte, North Carolina', without mixing states."""
    qc = (query_city or "").strip().lower()
    if not qc:
        return True
    l_parts = [p.strip() for p in (listing_city or "").strip().lower().split(",") if p.strip()]
    l_city = l_parts[0] if l_parts else ""
    l_region = l_parts[1] if len(l_parts) > 1 else (listing_state or "").strip().lower()
    l_country = l_parts[2] if len(l_parts) > 2 else ""

    q_parts = [p.strip() for p in qc.split(",") if p.strip()]
    q_city = q_parts[0] if q_parts else ""
    q_region = q_parts[1] if len(q_parts) > 1 else ""
    q_country = q_parts[2] if len(q_parts) > 2 else ""

    if not q_region:
        return q_city in l_city or (bool(l_region) and _norm_region(q_city) == _norm_region(l_region))
    if l_city != q_city:
        return False
    if l_region and _norm_region(l_region) != _norm_region(q_region):
        return False
    if l_country and q_country and l_country != q_country:
        return False
    return True


def search(
    session: Session,
    *,
    city: str | None,
    nights: int | None,
    earliest: date,
    latest: date,
    exclude_user: int | None,
    circle_id: int | None = None,
) -> list[tuple[Home, date, date]]:
    q = select(Home).where(Home.active == True)  # noqa: E712
    if exclude_user:
        q = q.where(Home.owner_id != exclude_user)
    if circle_id:
        members = select(CircleMember.user_id).where(CircleMember.circle_id == circle_id)
        q = q.where(Home.owner_id.in_(members))  # type: ignore[attr-defined]
    results = []
    for home in session.exec(q).all():
        if city and not city_matches(home.city, city, home.state):
            continue
        stay = first_fit(session, home, nights, earliest, latest)
        if stay:
            results.append((home, stay[0], stay[1]))
    results.sort(key=lambda r: r[1])
    return results


@dataclass
class Edge:
    guest: User
    host: User
    home: Home
    start: date
    end: date
    city: str


def _edges_from(session: Session, guest: User) -> list[Edge]:
    edges = []
    for wish in session.exec(select(Wish).where(Wish.user_id == guest.id)).all():
        for home, start, end in search(
            session,
            city=wish.city,
            nights=wish.nights,
            earliest=wish.earliest,
            latest=wish.latest,
            exclude_user=guest.id,
        ):
            edges.append(Edge(guest, session.get(User, home.owner_id), home, start, end, wish.city))
    return edges


def find_chains(session: Session, user: User, limit: int = 10) -> list[list[Edge]]:
    """Cycles user -> host1 -> host2 ... -> user where every member stays with the next one."""
    cache: dict[int, list[Edge]] = {}

    def edges(u: User) -> list[Edge]:
        if u.id not in cache:
            cache[u.id] = _edges_from(session, u)
        return cache[u.id]

    chains: list[list[Edge]] = []

    def dfs(path: list[Edge], visited: set[int]) -> None:
        if len(chains) >= limit:
            return
        current = path[-1].host
        for e in edges(current):
            if e.host.id == user.id:
                chains.append(path + [e])
            elif e.host.id not in visited and len(path) + 1 < MAX_CHAIN:
                dfs(path + [e], visited | {e.host.id})

    for e in edges(user):
        dfs([e], {user.id, e.host.id})
    chains.sort(key=len)
    return chains
