export type Mini = { id: number; name: string; avatar_url: string; verified?: boolean };
export type CircleRef = { id: number; name: string; private: boolean };

export type User = Mini & {
  bio: string;
  city: string;
  verified: boolean;
  rating: number | null;
  review_count: number;
  completed_swaps: number;
  circles: CircleRef[];
  member_since: string;
};

export type Me = User & { email: string; credits: number; accepted_terms: boolean };

export type HouseRules = {
  smoking: boolean;
  pets: boolean;
  parties: boolean;
  children: boolean;
  quiet_hours: string;
  max_guests?: number | null;
};

export type Availability = { id: number; start: string; end: string; min_nights: number };

export type HomeBrief = {
  id: number;
  title: string;
  city: string;
  state: string;
  photo: string | null;
  bedrooms: number;
  bathrooms: number;
  sleeps: number;
  credits_per_night: number;
  car_included: boolean;
  pet_care: boolean;
  rating: number | null;
  review_count: number;
  owner: Mini;
};

export type Review = {
  id: number;
  rating: number;
  body: string;
  created_at: string;
  author: { id: number; name: string; avatar_url: string };
};

export type Home = {
  id: number;
  owner_id: number;
  title: string;
  description: string;
  city: string;
  state: string;
  bedrooms: number;
  bathrooms: number;
  sleeps: number;
  credits_per_night: number;
  photos: string[];
  amenities: string[];
  house_rules: HouseRules;
  house_rules_note: string;
  car_included: boolean;
  pet_care: boolean;
  insured: boolean;
  active: boolean;
  rating: number | null;
  review_count: number;
  availability: Availability[];
  owner?: User;
  reviews?: Review[];
};

export type SearchResult = { home: HomeBrief; start: string; end: string; nights: number; total_credits: number };

export type SwapStatus = 'pending' | 'chain_proposed' | 'accepted' | 'declined' | 'cancelled' | 'completed';

export type Report = { id: number; kind: string; description: string; amount_claimed: number; status: string };

export type Swap = {
  id: number;
  status: SwapStatus;
  role: 'guest' | 'host';
  start: string;
  end: string;
  nights: number;
  credits: number;
  note: string;
  chain_id: string | null;
  guest_signed: boolean;
  host_signed: boolean;
  checkin_done: boolean;
  checkout_done: boolean;
  cancelled_by: string | null;
  refund: number;
  reviewed: boolean;
  created_at: string;
  home: HomeBrief;
  house_rules: HouseRules;
  house_rules_note: string;
  guest: Mini;
  host: Mini;
  reports?: Report[];
  chain?: ChainLink[];
};

export type Message = { id: number; body: string; sender_id: number; mine: boolean; created_at: string };

export type Wish = { id: number; city: string; nights: number; earliest: string; latest: string };

export type ChainStep = { guest: Mini; host: Mini; home: HomeBrief; start: string; end: string; nights: number };
export type Chain = { size: number; steps: ChainStep[] };

export type Circle = {
  id: number;
  name: string;
  description: string;
  private: boolean;
  member_count: number;
  home_count: number;
  is_member: boolean;
  join_code?: string;
};

export type CreditTxn = { id: number; amount: number; reason: string; swap_id: number | null; created_at: string };

export type PublicProfile = User & {
  homes: HomeBrief[];
  reviews: { id: number; rating: number; body: string; author_name: string }[];
};

export type ChainLink = {
  id: number;
  status: SwapStatus;
  guest_name: string;
  host_name: string;
  city: string;
  start?: string;
  end?: string;
  credits?: number;
};

export type CommunityListingType = 'help_request' | 'help_offer' | 'giveaway' | 'swap' | 'borrow' | 'lend';

export type CommunityListing = {
  id: string;
  owner_id: number;
  listing_type: CommunityListingType;
  category: string;
  title: string;
  description: string;
  city: string;
  zip_code: string;
  neighborhood: string;
  schedule_note: string;
  duration_minutes: number | null;
  help_capacity: number;
  accepted_count: number;
  like_count?: number;
  comment_count?: number;
  liked_by_me?: boolean;
  saved_by_me?: boolean;
  offered_item: string | null;
  desired_item: string | null;
  photos: string[];
  moderation_state: string;
  lifecycle_status: string;
  free_only: boolean;
  created_at: string;
  owner: { id: number; name: string; avatar_url: string; neighborhood: string; city: string; verified?: boolean };
};

export type CommunityOffer = {
  id: string;
  listing_id: string;
  listing_title: string;
  listing_type: string;
  owner_id: number | null;
  requester_id: number;
  requester: { id: number; name: string; avatar_url: string };
  message: string;
  proposed_schedule: string | null;
  proposed_item: string | null;
  status: string;
  accepted_at: string | null;
  owner_confirmed: boolean;
  requester_confirmed: boolean;
  returned: boolean;
  reviewed: boolean;
  created_at: string;
};

export type CommunityMessage = {
  id: string;
  offer_id: string;
  sender_id: number;
  sender_name: string;
  body: string;
  created_at: string;
};

export type ListingComment = {
  id: string;
  user_id: number;
  author_name: string;
  author_avatar: string;
  body: string;
  mine: boolean;
  created_at: string;
};

export type NotificationSummary = {
  unread_count: number;
  pending_swaps: number;
  pending_community_offers: number;
  preferences: {
    offers_enabled: boolean;
    messages_enabled: boolean;
    comments_enabled: boolean;
    community_updates: boolean;
  };
  last_read_at: string;
};

export type SavedItemsResponse = {
  community: CommunityListing[];
  homes: HomeBrief[];
  count: number;
};

export type DirectConversation = {
  id: string;
  status: 'pending' | 'accepted' | 'declined';
  requested_by_id: number;
  i_requested: boolean;
  archived: boolean;
  muted: boolean;
  other: {
    id: number;
    name: string;
    avatar_url: string;
    city: string;
    verified: boolean;
    online: boolean;
  };
  last_message: {
    id: string;
    body: string;
    sender_id: number;
    created_at: string;
  } | null;
  unread_count: number;
  updated_at: string;
};

export type DirectMessage = {
  id: string;
  conversation_id: string;
  sender_id: number;
  sender_name: string;
  body: string;
  media_url: string;
  reply_to_id: string | null;
  reactions: Record<string, number[]>;
  delivered_at: string | null;
  read_at: string | null;
  created_at: string;
};

export type CallSession = {
  id: string;
  conversation_id: string;
  caller_id: number;
  callee_id: number;
  call_type: 'voice' | 'video';
  status: 'ringing' | 'active' | 'ended' | 'missed' | 'declined';
  started_at: string;
  ended_at: string | null;
  duration_sec: number;
};

export type ScheduledCall = {
  id: string;
  conversation_id: string;
  proposer_id: number;
  invitee_id: number;
  call_type: 'voice' | 'video';
  scheduled_for_utc: string;
  proposer_tz: string;
  status: 'proposed' | 'accepted' | 'declined' | 'cancelled';
  note: string;
  created_at: string;
};

export type IceConfig = {
  iceServers: { urls: string | string[]; username?: string; credential?: string }[];
  turn_configured: boolean;
};

export type PresencePrefs = {
  show_online_status: boolean;
  allow_calls_from_contacts: boolean;
  preferred_destinations: string[];
};

export type GroupCategory = {
  key: string;
  label: string;
};

export type CommunityGroup = {
  id: string;
  creator_id: number;
  name: string;
  description: string;
  category: string;
  city: string;
  country: string;
  language: string;
  platform: 'swapnest' | 'whatsapp' | 'facebook' | 'telegram';
  invite_url: string;
  organizer_authorized: boolean;
  member_count: number;
  joined_by_me: boolean;
  created_at: string;
};

export type ReciprocalMatch = {
  my_home: HomeBrief;
  their_home: HomeBrief;
  my_available_window: { start: string; end: string };
  their_available_window: { start: string; end: string };
  reason: string;
};
