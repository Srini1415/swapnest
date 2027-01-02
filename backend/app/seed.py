"""Demo data for local development only. Every member's password is `password123`."""

import json
from datetime import date, timedelta

from sqlmodel import Session, select

from .db import engine, init_db
from .models import (
    Availability,
    Circle,
    CircleMember,
    CommunityListing,
    CreditTxn,
    Home,
    Message,
    Review,
    Swap,
    User,
    Wish,
    utcnow,
)
from .security import hash_password


def _img(photo_id: str) -> str:
    return f"https://images.unsplash.com/photo-{photo_id}?w=1200&q=80&auto=format&fit=crop"


def _rules(**kw) -> str:
    base = {"smoking": False, "pets": False, "parties": False, "children": True, "quiet_hours": "10pm - 7am", "max_guests": None}
    base.update(kw)
    return json.dumps(base)


MEMBERS = [
    ("Srini V.", "srini@example.com", "Charlotte", "28277", "Ballantyne", "Software engineer in Charlotte. Love travelling with family during school breaks.", "men/32", 320),
    ("Meera K.", "meera@example.com", "Boston", "02215", "Fenway", "Nurse at Mass General. Weekend hiker, plant parent.", "women/44", 300),
    ("Dan R.", "dan@example.com", "New York", "11211", "Williamsburg", "Photographer in Brooklyn. Collector of vinyl and good coffee.", "men/75", 300),
    ("Aisha B.", "aisha@example.com", "Austin", "78702", "East Austin", "UX designer. Always hunting for the best tacos.", "women/68", 300),
    ("Priya S.", "priya@example.com", "Denver", "80401", "Golden", "Teacher and trail runner. Our dog Milo loves visitors.", "women/21", 300),
    ("Mike T.", "mike@example.com", "Seattle", "98107", "Ballard", "Product manager, dad of two, rainy-day board game fan.", "men/46", 300),
]

HOMES = [
    dict(
        title="Bright 4BR family house in Ballantyne", city="Charlotte", state="NC", bedrooms=4, bathrooms=3, sleeps=7,
        credits_per_night=45, car_included=True, insured=True,
        description="Quiet cul-de-sac in south Charlotte, 15 min from uptown. Great for families: fenced backyard, playroom, two car garage and a fully stocked kitchen.",
        photos=["1568605114967-8130f3a36994", "1484154218962-a197022b5858", "1505691938895-1758d7feb511"],
        amenities=["Wifi", "Washer/Dryer", "Kitchen", "Backyard", "Crib", "Free parking"],
        rules=_rules(children=True), note="Please water the tomatoes on the deck. Shoes off inside.",
        windows=[(20, 32, 2), (75, 90, 2)],
    ),
    dict(
        title="Sunny 2BR condo near Fenway", city="Boston", state="MA", bedrooms=2, bathrooms=1, sleeps=4,
        credits_per_night=50, insured=True,
        description="Top-floor condo with bay windows, a 5 minute walk from Fenway Park and the Green Line.",
        photos=["1502672260266-1c1ef2d93688", "1493809842364-78817add7ffb", "1556909114-f6e7ad7d3136"],
        amenities=["Wifi", "Kitchen", "Near transit", "Workspace", "Air conditioning"],
        rules=_rules(), note="Recycling goes out Tuesday night.",
        windows=[(18, 40, 3)],
    ),
    dict(
        title="Loft-style 1BR in Williamsburg", city="New York", state="NY", bedrooms=1, bathrooms=1, sleeps=2,
        credits_per_night=70,
        description="Top-floor apartment with skyline views, a record collection and a roof terrace. Two blocks from the Bedford Ave L stop.",
        photos=["1522708323590-d24dbb6b0267", "1586023492125-27b2c045efd7", "1560448204-e02f11c3d0e2"],
        amenities=["Wifi", "Roof terrace", "Kitchen", "Near transit", "Workspace"],
        rules=_rules(children=False, quiet_hours="10pm - 8am", max_guests=2), note="Please strip the bed before you leave.",
        windows=[(15, 40, 2), (95, 110, 2)],
    ),
    dict(
        title="Cosy 2BR bungalow in East Austin", city="Austin", state="TX", bedrooms=2, bathrooms=2, sleeps=4,
        credits_per_night=40,
        description="Colourful bungalow with a shaded porch and hammock, walking distance to food trucks and live music.",
        photos=["1570129477492-45c003edd2be", "1513694203232-719a280e022f"],
        amenities=["Wifi", "Kitchen", "Air conditioning", "Free parking", "Backyard"],
        rules=_rules(pets=True), note="",
        windows=[(10, 25, 2), (60, 80, 3)],
    ),
    dict(
        title="Mountain-view townhouse in Golden", city="Denver", state="CO", bedrooms=3, bathrooms=2, sleeps=6,
        credits_per_night=45, pet_care=True, insured=True,
        description="Wake up to the foothills. 20 minutes to Red Rocks, an hour to the ski slopes. Milo the golden retriever would love a walk each day.",
        photos=["1600596542815-ffad4c1539a9", "1600585154340-be6161a56a0c"],
        amenities=["Wifi", "Kitchen", "Fireplace", "Washer/Dryer", "Free parking"],
        rules=_rules(pets=True), note="Pet care: one walk a day for Milo, food is in the pantry.",
        windows=[(30, 60, 3)],
    ),
    dict(
        title="Craftsman home in Ballard", city="Seattle", state="WA", bedrooms=3, bathrooms=2, sleeps=5,
        credits_per_night=55, car_included=True,
        description="Classic craftsman with a big porch, close to the Ballard Locks, the farmers market and Golden Gardens beach.",
        photos=["1564013799919-ab600027ffc6", "1505691938895-1758d7feb511"],
        amenities=["Wifi", "Kitchen", "Washer/Dryer", "Crib", "Backyard", "Fireplace"],
        rules=_rules(), note="",
        windows=[(25, 45, 2)],
    ),
]


def seed(session: Session) -> None:
    today = date.today()
    d = lambda n: today + timedelta(days=n)  # noqa: E731
    users = []
    for name, email, city, zip_code, neighborhood, bio, avatar, credits in MEMBERS:
        u = User(
            name=name,
            email=email,
            city=city,
            zip_code=zip_code,
            neighborhood=neighborhood,
            bio=bio,
            credits=credits,
            verified=True,
            avatar_url=f"https://randomuser.me/api/portraits/{avatar}.jpg",
            password_hash=hash_password("password123"),
            accepted_terms_at=utcnow(),
        )
        session.add(u)
        users.append(u)
    session.commit()
    for u in users:
        session.refresh(u)
        session.add(CreditTxn(user_id=u.id, amount=u.credits, reason="Welcome credits"))

    homes = []
    for owner, h in zip(users, HOMES):
        home = Home(
            owner_id=owner.id,
            title=h["title"],
            description=h["description"],
            city=h["city"],
            state=h["state"],
            bedrooms=h["bedrooms"],
            bathrooms=h["bathrooms"],
            sleeps=h["sleeps"],
            credits_per_night=h["credits_per_night"],
            photos_json=json.dumps([_img(p) for p in h["photos"]]),
            amenities_json=json.dumps(h["amenities"]),
            house_rules_json=h["rules"],
            house_rules_note=h["note"],
            car_included=h.get("car_included", False),
            pet_care=h.get("pet_care", False),
            insured=h.get("insured", False),
        )
        session.add(home)
        homes.append((home, h["windows"]))
    session.commit()
    for home, windows in homes:
        session.refresh(home)
        for start, end, min_n in windows:
            session.add(Availability(home_id=home.id, start=d(start), end=d(end), min_nights=min_n))

    srini, meera, dan, aisha, priya, mike = users
    charlotte, boston, nyc, austin, denver, seattle = (h for h, _ in homes)

    session.add(Wish(user_id=srini.id, city="Boston", nights=5, earliest=d(18), latest=d(40)))
    session.add(Wish(user_id=meera.id, city="New York", nights=4, earliest=d(15), latest=d(40)))
    session.add(Wish(user_id=dan.id, city="Charlotte", nights=5, earliest=d(18), latest=d(35)))
    session.add(Wish(user_id=aisha.id, city="Seattle", nights=4, earliest=d(20), latest=d(60)))

    circles = [
        Circle(name="Charlotte Tech Families", description="Engineers and their families around Charlotte swapping during school breaks.", created_by=srini.id),
        Circle(name="Open Community", description="Everyone on SwapNest. Verified members only.", created_by=srini.id),
        Circle(name="Healthcare Heroes", description="Nurses, doctors and hospital staff who travel on odd schedules.", created_by=meera.id),
        Circle(name="NC State Alumni", description="Private circle for Wolfpack alumni.", private=True, join_code="WOLF42", created_by=srini.id),
    ]
    for c in circles:
        session.add(c)
    session.commit()
    members = {0: [srini, aisha, mike], 1: users, 2: [meera, priya], 3: [srini, priya]}
    for idx, people in members.items():
        session.refresh(circles[idx])
        for p in people:
            session.add(CircleMember(circle_id=circles[idx].id, user_id=p.id))

    history = [
        (aisha, srini, charlotte, -60, 5, 5, "Spotless home and the backyard was perfect for the kids. Srini left a great list of local spots."),
        (mike, srini, charlotte, -40, 4, 5, "Felt like home. The car made everything easy."),
        (srini, priya, denver, -30, 4, 5, "Milo is the best dog. Views were unreal."),
    ]
    for guest, host, home, start, nights, rating, body in history:
        s = Swap(
            guest_id=guest.id, host_id=host.id, home_id=home.id, start=d(start), end=d(start + nights), nights=nights,
            credits=nights * home.credits_per_night, status="completed", guest_signed=True, host_signed=True,
            checkin_done=True, checkout_done=True,
        )
        session.add(s)
        session.commit()
        session.refresh(s)
        session.add(Review(swap_id=s.id, author_id=guest.id, target_user_id=host.id, home_id=home.id, rating=rating, body=body))
        session.add(Review(swap_id=s.id, author_id=host.id, target_user_id=guest.id, rating=5, body="Wonderful guest, left the place better than they found it."))

    pending = Swap(
        guest_id=priya.id, host_id=srini.id, home_id=charlotte.id, start=d(76), end=d(80), nights=4,
        credits=4 * charlotte.credits_per_night, note="Hi Srini! We'd love to visit family in Charlotte over those dates.",
    )
    session.add(pending)
    session.commit()
    session.refresh(pending)
    session.add(Message(swap_id=pending.id, sender_id=priya.id, body=pending.note))

    # Synthetic Charlotte pilot community listings (development only, zero credits)
    community = [
        CommunityListing(
            owner_id=srini.id,
            listing_type="help_request",
            category="moving",
            title="Need 2 neighbors to help move a sofa",
            description="Moving a 3-seat sofa up one flight of stairs Saturday morning. Takes ~30 minutes.",
            city="Charlotte, NC",
            zip_code="28277",
            neighborhood="Ballantyne",
            schedule_note="Saturday 10:00 AM",
            duration_minutes=30,
            help_capacity=2,
            photos_json=json.dumps([
                "https://images.unsplash.com/photo-1555041469-a586c61ea9bc?auto=format&fit=crop&w=900&q=80",
            ]),
        ),
        CommunityListing(
            owner_id=meera.id,
            listing_type="lend",
            category="tools",
            title="Cordless drill & bit set to borrow",
            description="Happy to lend my 20V cordless drill for weekend projects in Charlotte.",
            city="Charlotte, NC",
            zip_code="28203",
            neighborhood="South End",
            schedule_note="Weekends or evenings",
            offered_item="20V Cordless Drill + Bits",
            help_capacity=1,
            photos_json=json.dumps([
                "https://images.unsplash.com/photo-1504148455328-c376907d081c?auto=format&fit=crop&w=900&q=80",
            ]),
        ),
        CommunityListing(
            owner_id=dan.id,
            listing_type="giveaway",
            category="furniture",
            title="Free oak side table",
            description="Sturdy wooden side table in good condition, free porch pickup.",
            city="Charlotte, NC",
            zip_code="28205",
            neighborhood="Plaza Midwood",
            offered_item="Oak side table",
            help_capacity=1,
            photos_json=json.dumps([
                "https://images.unsplash.com/photo-1532372320572-cda25653a26d?auto=format&fit=crop&w=900&q=80",
            ]),
        ),
        CommunityListing(
            owner_id=priya.id,
            listing_type="swap",
            category="garden",
            title="Swap potted monstera for patio herbs",
            description="Healthy rooted monstera in a ceramic planter — happy to trade for basil, rosemary, or mint.",
            city="Charlotte, NC",
            zip_code="28205",
            neighborhood="NoDa",
            schedule_note="Weekday evenings",
            offered_item="Potted monstera",
            desired_item="Fresh patio herbs",
            help_capacity=1,
            photos_json=json.dumps([
                "https://images.unsplash.com/photo-1545241047-6083a3684587?auto=format&fit=crop&w=900&q=80",
            ]),
        ),
        CommunityListing(
            owner_id=aisha.id,
            listing_type="help_offer",
            category="community",
            title="Happy to help with weekend yard cleanup",
            description="Free Sunday morning to help a neighbor rake leaves, trim hedges, or haul garden bags.",
            city="Charlotte, NC",
            zip_code="28203",
            neighborhood="Dilworth",
            schedule_note="Sunday 9:00 AM - 12:00 PM",
            duration_minutes=90,
            help_capacity=2,
            photos_json=json.dumps([
                "https://images.unsplash.com/photo-1416879595882-3373a0480b5b?auto=format&fit=crop&w=900&q=80",
            ]),
        ),
        CommunityListing(
            owner_id=mike.id,
            listing_type="borrow",
            category="outdoor",
            title="Looking to borrow a 2-person camping tent",
            description="Planning a quick Blue Ridge weekend trip and would love to borrow a clean tent for 2 nights.",
            city="Charlotte, NC",
            zip_code="28207",
            neighborhood="Myers Park",
            schedule_note="Next Friday - Sunday",
            desired_item="2-person camping tent",
            help_capacity=1,
            photos_json=json.dumps([
                "https://images.unsplash.com/photo-1504280390367-361c6d9f38f4?auto=format&fit=crop&w=900&q=80",
            ]),
        ),
    ]
    for item in community:
        session.add(item)

    from .models import CommunityGroup, CommunityGroupMember, DirectConversation, DirectMessage

    groups = [
        CommunityGroup(
            creator_id=srini.id,
            name="Charlotte Telugu Families",
            description="Weekend potlucks, festivals, kids activities, and newcomer help across Charlotte.",
            category="telugu",
            city="Charlotte, NC",
            country="USA",
            language="Telugu / English",
            platform="swapnest",
            member_count=1,
        ),
        CommunityGroup(
            creator_id=priya.id,
            name="South End Buy Nothing & Free Sharing",
            description="100% free giveaways, tool lending, and neighbor-to-neighbor help in South End.",
            category="buy_nothing",
            city="Charlotte, NC",
            country="USA",
            language="English",
            platform="swapnest",
            member_count=1,
        ),
        CommunityGroup(
            creator_id=mike.id,
            name="Charlotte Weekend Cricket & Sports",
            description="Friendly Saturday morning tennis-ball cricket, pickleball, and running meetups.",
            category="sports_cricket",
            city="Charlotte, NC",
            country="USA",
            language="English / Hindi / Telugu",
            platform="swapnest",
            member_count=1,
        ),
        CommunityGroup(
            creator_id=aisha.id,
            name="Worldwide Free Home Swappers",
            description="Connect with families open to mutual home exchanges across the US, Europe, and Asia.",
            category="home_exchanges",
            city="Worldwide",
            country="Global",
            language="English",
            platform="swapnest",
            member_count=1,
        ),
    ]
    for grp in groups:
        session.add(grp)
    session.flush()
    for grp in groups:
        session.add(CommunityGroupMember(group_id=grp.id, user_id=grp.creator_id, role="admin"))

    a, b = (srini.id, aisha.id) if srini.id < aisha.id else (aisha.id, srini.id)
    dm = DirectConversation(
        participant_a_id=a,
        participant_b_id=b,
        requested_by_id=aisha.id,
        status="accepted",
    )
    session.add(dm)
    session.flush()
    session.add(
        DirectMessage(
            conversation_id=dm.id,
            sender_id=aisha.id,
            body="Hi Srini! Would love to chat about a weekend home swap or borrowing tools anytime.",
        )
    )
    session.commit()


def seed_if_empty() -> None:
    with Session(engine) as session:
        if session.exec(select(User)).first() is None:
            seed(session)


if __name__ == "__main__":
    init_db()
    seed_if_empty()
    print("Seeded demo data. Sign in as srini@example.com / password123")
