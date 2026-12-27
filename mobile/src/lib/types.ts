export type ListingType = 'help_request' | 'help_offer' | 'giveaway' | 'swap' | 'borrow' | 'lend';

export type SignalStatus = 'pending' | 'verified' | 'revoked' | 'expired' | 'unavailable';

export type VerificationSignal = {
  signal_type: 'email_verified' | 'phone_verified' | 'linkedin_connected' | 'identity_provider';
  label: string;
  scope: string;
  status: SignalStatus;
  issuer: string | null;
  verified_at: string | null;
  expires_at: string | null;
  provider_configured: boolean;
};

export type ProfilePrivate = {
  id: string;
  email: string;
  display_name: string;
  avatar_url: string | null;
  bio: string;
  city: string;
  zip_code: string;
  neighborhood: string;
  rounded_lat: number | null;
  rounded_lng: number | null;
  account_status: 'active' | 'restricted' | 'suspended' | 'deleted';
  role: 'member' | 'moderator' | 'admin';
  is_adult_confirmed: boolean;
  consent_terms_version: string;
  consent_privacy_version: string;
  accepted_terms_at: string | null;
  member_since: string;
  completed_exchanges_count: number;
  verification_signals: VerificationSignal[];
};

export type ProfilePublic = {
  id: string;
  display_name: string;
  avatar_url: string | null;
  bio: string;
  city: string;
  neighborhood: string;
  member_since: string;
  completed_exchanges_count: number;
  verification_signals: VerificationSignal[];
};

export type DeletionRequestItem = {
  id: string;
  status: 'requested' | 'processing' | 'completed' | 'canceled';
  created_at: string;
  updated_at?: string;
};

export type PoliciesResponse = {
  terms_version: string;
  privacy_version: string;
  support_email: string;
  pilot_area: string;
  principles: string[];
  prohibited: string[];
  emergency_notice: string;
  account_deletion: {
    in_app: string;
    web_endpoint: string;
    summary: string;
  };
};

export const LISTING_TYPES: { key: ListingType; label: string; example: string }[] = [
  { key: 'help_request', label: 'Request help', example: 'Two neighbors to move a sofa for 30 min' },
  { key: 'help_offer', label: 'Offer help', example: 'Happy to help assemble flat-pack furniture' },
  { key: 'giveaway', label: 'Give away', example: 'Free side table or books for pickup' },
  { key: 'swap', label: 'Swap items', example: 'Trade a desk for a bookshelf' },
  { key: 'borrow', label: 'Borrow', example: 'Borrow a cordless drill for two days' },
  { key: 'lend', label: 'Lend', example: 'Lending a step ladder or pressure washer' },
];
