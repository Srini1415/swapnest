-- SwapNest Unified Schema Migration 001 (PostgreSQL & SQLite compatible)
-- Preserves full home-exchange + credits tables and adds free community marketplace,
-- private chat, safety/moderation, private media metadata, and account deletion.

CREATE TABLE IF NOT EXISTS "user" (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    bio TEXT NOT NULL DEFAULT '',
    avatar_url TEXT NOT NULL DEFAULT '',
    city TEXT NOT NULL DEFAULT '',
    zip_code TEXT NOT NULL DEFAULT '',
    neighborhood TEXT NOT NULL DEFAULT '',
    rounded_lat DOUBLE PRECISION,
    rounded_lng DOUBLE PRECISION,
    credits INTEGER NOT NULL DEFAULT 300,
    verified BOOLEAN NOT NULL DEFAULT FALSE,
    account_status TEXT NOT NULL DEFAULT 'active',
    role TEXT NOT NULL DEFAULT 'member',
    token_version INTEGER NOT NULL DEFAULT 1,
    is_adult_confirmed BOOLEAN NOT NULL DEFAULT TRUE,
    consent_terms_version TEXT NOT NULL DEFAULT '2026-12-v1',
    accepted_terms_at TIMESTAMP,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS home (
    id INTEGER PRIMARY KEY,
    owner_id INTEGER NOT NULL REFERENCES "user"(id),
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    city TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT '',
    bedrooms INTEGER NOT NULL DEFAULT 1,
    bathrooms INTEGER NOT NULL DEFAULT 1,
    sleeps INTEGER NOT NULL DEFAULT 2,
    credits_per_night INTEGER NOT NULL DEFAULT 40,
    photos_json TEXT NOT NULL DEFAULT '[]',
    amenities_json TEXT NOT NULL DEFAULT '[]',
    house_rules_json TEXT NOT NULL DEFAULT '{}',
    house_rules_note TEXT NOT NULL DEFAULT '',
    car_included BOOLEAN NOT NULL DEFAULT FALSE,
    pet_care BOOLEAN NOT NULL DEFAULT FALSE,
    insured BOOLEAN NOT NULL DEFAULT FALSE,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS availability (
    id INTEGER PRIMARY KEY,
    home_id INTEGER NOT NULL REFERENCES home(id),
    start DATE NOT NULL,
    "end" DATE NOT NULL,
    min_nights INTEGER NOT NULL DEFAULT 2
);

CREATE TABLE IF NOT EXISTS wish (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES "user"(id),
    city TEXT NOT NULL,
    nights INTEGER NOT NULL DEFAULT 5,
    earliest DATE NOT NULL,
    latest DATE NOT NULL
);

CREATE TABLE IF NOT EXISTS swap (
    id INTEGER PRIMARY KEY,
    guest_id INTEGER NOT NULL REFERENCES "user"(id),
    host_id INTEGER NOT NULL REFERENCES "user"(id),
    home_id INTEGER NOT NULL REFERENCES home(id),
    start DATE NOT NULL,
    "end" DATE NOT NULL,
    nights INTEGER NOT NULL,
    credits INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    note TEXT NOT NULL DEFAULT '',
    chain_id TEXT,
    guest_signed BOOLEAN NOT NULL DEFAULT FALSE,
    host_signed BOOLEAN NOT NULL DEFAULT FALSE,
    checkin_done BOOLEAN NOT NULL DEFAULT FALSE,
    checkout_done BOOLEAN NOT NULL DEFAULT FALSE,
    cancelled_by INTEGER,
    refund INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS message (
    id INTEGER PRIMARY KEY,
    swap_id INTEGER NOT NULL REFERENCES swap(id),
    sender_id INTEGER NOT NULL REFERENCES "user"(id),
    body TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS review (
    id INTEGER PRIMARY KEY,
    swap_id INTEGER NOT NULL REFERENCES swap(id),
    author_id INTEGER NOT NULL REFERENCES "user"(id),
    target_user_id INTEGER NOT NULL REFERENCES "user"(id),
    home_id INTEGER REFERENCES home(id),
    rating INTEGER NOT NULL,
    body TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS circle (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    private BOOLEAN NOT NULL DEFAULT FALSE,
    join_code TEXT NOT NULL DEFAULT '',
    created_by INTEGER NOT NULL REFERENCES "user"(id)
);

CREATE TABLE IF NOT EXISTS circlemember (
    circle_id INTEGER NOT NULL REFERENCES circle(id),
    user_id INTEGER NOT NULL REFERENCES "user"(id),
    PRIMARY KEY (circle_id, user_id)
);

CREATE TABLE IF NOT EXISTS credittxn (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES "user"(id),
    amount INTEGER NOT NULL,
    reason TEXT NOT NULL,
    swap_id INTEGER,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS report (
    id INTEGER PRIMARY KEY,
    swap_id INTEGER NOT NULL REFERENCES swap(id),
    reporter_id INTEGER NOT NULL REFERENCES "user"(id),
    kind TEXT NOT NULL,
    description TEXT NOT NULL,
    amount_claimed INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'open',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS community_listings (
    id TEXT PRIMARY KEY,
    owner_id INTEGER NOT NULL REFERENCES "user"(id),
    listing_type TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'general',
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    city TEXT NOT NULL DEFAULT 'Charlotte, NC',
    zip_code TEXT NOT NULL DEFAULT '',
    neighborhood TEXT NOT NULL DEFAULT '',
    rounded_lat DOUBLE PRECISION,
    rounded_lng DOUBLE PRECISION,
    schedule_note TEXT NOT NULL DEFAULT '',
    duration_minutes INTEGER,
    help_capacity INTEGER NOT NULL DEFAULT 1,
    offered_item TEXT,
    desired_item TEXT,
    photos_json TEXT NOT NULL DEFAULT '[]',
    moderation_state TEXT NOT NULL DEFAULT 'approved',
    lifecycle_status TEXT NOT NULL DEFAULT 'open',
    idempotency_key TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS community_offers (
    id TEXT PRIMARY KEY,
    listing_id TEXT NOT NULL REFERENCES community_listings(id),
    requester_id INTEGER NOT NULL REFERENCES "user"(id),
    message TEXT NOT NULL DEFAULT '',
    proposed_schedule TEXT,
    proposed_item TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    accepted_at TIMESTAMP,
    owner_confirmed_at TIMESTAMP,
    requester_confirmed_at TIMESTAMP,
    returned_at TIMESTAMP,
    idempotency_key TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS community_messages (
    id TEXT PRIMARY KEY,
    offer_id TEXT NOT NULL REFERENCES community_offers(id),
    sender_id INTEGER NOT NULL REFERENCES "user"(id),
    body TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS community_reviews (
    id TEXT PRIMARY KEY,
    offer_id TEXT NOT NULL REFERENCES community_offers(id),
    reviewer_id INTEGER NOT NULL REFERENCES "user"(id),
    recipient_id INTEGER NOT NULL REFERENCES "user"(id),
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    body TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (offer_id, reviewer_id)
);

CREATE TABLE IF NOT EXISTS media_objects (
    id TEXT PRIMARY KEY,
    owner_id INTEGER NOT NULL REFERENCES "user"(id),
    scope TEXT NOT NULL DEFAULT 'general',
    object_path TEXT NOT NULL UNIQUE,
    mime_type TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS verification_signals (
    id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES "user"(id),
    signal_type TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    issuer TEXT NOT NULL DEFAULT 'swapnest',
    verified_at TIMESTAMP,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, signal_type)
);

CREATE TABLE IF NOT EXISTS user_blocks (
    id TEXT PRIMARY KEY,
    blocker_id INTEGER NOT NULL REFERENCES "user"(id),
    blocked_id INTEGER NOT NULL REFERENCES "user"(id),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (blocker_id, blocked_id)
);

CREATE TABLE IF NOT EXISTS community_reports (
    id TEXT PRIMARY KEY,
    reporter_id INTEGER NOT NULL REFERENCES "user"(id),
    resource_type TEXT NOT NULL,
    resource_id TEXT NOT NULL,
    reason TEXT NOT NULL,
    details TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'open',
    assignee_id INTEGER REFERENCES "user"(id),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS audit_events (
    id TEXT PRIMARY KEY,
    actor_id INTEGER,
    action TEXT NOT NULL,
    target_type TEXT NOT NULL,
    target_id TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS deletion_requests (
    id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES "user"(id),
    status TEXT NOT NULL DEFAULT 'requested',
    reason TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_comm_listings_city ON community_listings(city, zip_code, listing_type);
CREATE INDEX IF NOT EXISTS idx_comm_offers_listing ON community_offers(listing_id, status);
CREATE INDEX IF NOT EXISTS idx_comm_messages_offer ON community_messages(offer_id, created_at);
