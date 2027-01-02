-- SwapNest migration 004: Real-time private chat, WebRTC calls, scheduled calls,
-- worldwide community groups directory, and user presence/swap preferences.

CREATE TABLE IF NOT EXISTS direct_conversations (
    id TEXT PRIMARY KEY,
    participant_a_id INTEGER NOT NULL REFERENCES "user"(id) ON DELETE CASCADE,
    participant_b_id INTEGER NOT NULL REFERENCES "user"(id) ON DELETE CASCADE,
    requested_by_id INTEGER NOT NULL REFERENCES "user"(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'pending',
    archived_by_a BOOLEAN NOT NULL DEFAULT FALSE,
    archived_by_b BOOLEAN NOT NULL DEFAULT FALSE,
    muted_by_a BOOLEAN NOT NULL DEFAULT FALSE,
    muted_by_b BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(participant_a_id, participant_b_id)
);
CREATE INDEX IF NOT EXISTS idx_dm_conv_a ON direct_conversations(participant_a_id, updated_at);
CREATE INDEX IF NOT EXISTS idx_dm_conv_b ON direct_conversations(participant_b_id, updated_at);

CREATE TABLE IF NOT EXISTS direct_messages (
    id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL REFERENCES direct_conversations(id) ON DELETE CASCADE,
    sender_id INTEGER NOT NULL REFERENCES "user"(id) ON DELETE CASCADE,
    body TEXT NOT NULL,
    media_url TEXT NOT NULL DEFAULT '',
    reply_to_id TEXT,
    reactions_json TEXT NOT NULL DEFAULT '{}',
    delivered_at TIMESTAMP,
    read_at TIMESTAMP,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_dm_msg_conv ON direct_messages(conversation_id, created_at);

CREATE TABLE IF NOT EXISTS call_sessions (
    id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL REFERENCES direct_conversations(id) ON DELETE CASCADE,
    caller_id INTEGER NOT NULL REFERENCES "user"(id) ON DELETE CASCADE,
    callee_id INTEGER NOT NULL REFERENCES "user"(id) ON DELETE CASCADE,
    call_type TEXT NOT NULL DEFAULT 'voice',
    status TEXT NOT NULL DEFAULT 'ringing',
    started_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    ended_at TIMESTAMP,
    duration_sec INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_call_sessions_conv ON call_sessions(conversation_id, started_at);

CREATE TABLE IF NOT EXISTS scheduled_calls (
    id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL REFERENCES direct_conversations(id) ON DELETE CASCADE,
    proposer_id INTEGER NOT NULL REFERENCES "user"(id) ON DELETE CASCADE,
    invitee_id INTEGER NOT NULL REFERENCES "user"(id) ON DELETE CASCADE,
    call_type TEXT NOT NULL DEFAULT 'video',
    scheduled_for_utc TIMESTAMP NOT NULL,
    proposer_tz TEXT NOT NULL DEFAULT 'UTC',
    status TEXT NOT NULL DEFAULT 'proposed',
    note TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_scheduled_calls_conv ON scheduled_calls(conversation_id, scheduled_for_utc);

CREATE TABLE IF NOT EXISTS community_groups (
    id TEXT PRIMARY KEY,
    creator_id INTEGER NOT NULL REFERENCES "user"(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL,
    city TEXT NOT NULL,
    country TEXT NOT NULL DEFAULT '',
    language TEXT NOT NULL DEFAULT 'English',
    platform TEXT NOT NULL DEFAULT 'swapnest',
    invite_url TEXT NOT NULL DEFAULT '',
    organizer_authorized BOOLEAN NOT NULL DEFAULT TRUE,
    member_count INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_community_groups_city ON community_groups(city, category);

CREATE TABLE IF NOT EXISTS community_group_members (
    id TEXT PRIMARY KEY,
    group_id TEXT NOT NULL REFERENCES community_groups(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES "user"(id) ON DELETE CASCADE,
    role TEXT NOT NULL DEFAULT 'member',
    joined_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(group_id, user_id)
);
CREATE INDEX IF NOT EXISTS idx_group_members_user ON community_group_members(user_id);

CREATE TABLE IF NOT EXISTS user_presence_prefs (
    user_id INTEGER PRIMARY KEY REFERENCES "user"(id) ON DELETE CASCADE,
    show_online_status BOOLEAN NOT NULL DEFAULT TRUE,
    interests_json TEXT NOT NULL DEFAULT '[]',
    preferred_destinations_json TEXT NOT NULL DEFAULT '[]',
    flexible_dates BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
