import type { PoliciesResponse } from './types';

export const FALLBACK_POLICIES: PoliciesResponse = {
  terms_version: '2026-12-v1',
  privacy_version: '2026-12-v1',
  support_email: 'support@swapnest.local',
  pilot_area: 'Charlotte, NC',
  principles: [
    'SwapNest is a free, no-payment neighborhood network. Never request or send money.',
    'Reciprocity is voluntary. Completing an exchange adds a record to your community profile, never a debt.',
    'Verification signals show specific verified facts (such as email or connected account). They do not guarantee personal safety.',
    'Use private in-app messaging to coordinate. Never post exact home addresses or private phone numbers publicly.',
  ],
  prohibited: [
    'Payments, cash requests, tips, or commercial listings',
    'Vehicle lending or swaps, rides, or transport of strangers',
    'Childcare, medical care, or licensed high-risk work',
    'Weapons, hazardous materials, or dangerous power/industrial equipment',
    'Harassment, scraping, fake profiles, or sharing others’ private information',
  ],
  emergency_notice: 'SwapNest is not an emergency service. If you are in immediate danger, call 911 or local emergency services.',
  account_deletion: {
    in_app: 'Profile -> Request account deletion',
    web_endpoint: '/public/account-deletion',
    summary:
      'Submitting a deletion request queues removal of your profile, listings, images, and messages except minimal records required for safety/abuse audit compliance.',
  },
};
