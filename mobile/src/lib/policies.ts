export type PolicySection = { id: string; title: string; icon: string; body: string[] };

export const POLICIES: PolicySection[] = [
  {
    id: 'how',
    title: 'How SwapNest works',
    icon: 'sync-outline',
    body: [
      'Members list their home for the dates they are away. Other members stay there for free while you are on your own trip.',
      'Hosting earns credits (credits per night × nights). You spend credits to stay anywhere else, so you never need to find someone who wants your exact city on your exact dates.',
      'Every new member starts with 300 credits. Credits have no cash value and cannot be bought, sold, or withdrawn.',
      'Swap chains link three or more members (A stays at B, B stays at C, C stays at A) so everyone travels where they want.',
    ],
  },
  {
    id: 'terms',
    title: 'Terms of Service',
    icon: 'document-text-outline',
    body: [
      'You must be 18 or older and the owner or authorized tenant of any home you list. Check your lease, HOA, and local short-term-stay rules before listing.',
      'SwapNest connects members; it is not a party to the stay agreement between guest and host. Members are responsible for their own homes, guests, and conduct.',
      'Listings must be accurate: photos, rooms, amenities, and house rules must reflect the real home.',
      'We may suspend accounts that break these terms or the community rules, or that receive serious unresolved reports.',
    ],
  },
  {
    id: 'community',
    title: 'Community rules',
    icon: 'people-outline',
    body: [
      'Treat every home better than you would a hotel. Leave it as clean as you found it.',
      'Follow the host’s house rules: smoking, pets, parties, quiet hours, and guest limits.',
      'Only the guests named in the swap may stay. No sub-letting or extra paid guests.',
      'Communicate in SwapNest messages so there is a record if anything goes wrong.',
      'No discrimination. Hosts may not decline a request because of race, religion, nationality, disability, gender, or sexual orientation.',
    ],
  },
  {
    id: 'cancellation',
    title: 'Cancellation policy',
    icon: 'calendar-outline',
    body: [
      'Credits are held from the guest only when the host accepts. Pending requests can be withdrawn at no cost.',
      'Guest cancels 14 or more days before check-in: full credit refund.',
      'Guest cancels 7–13 days before check-in: 50% refund; the host keeps the rest.',
      'Guest cancels less than 7 days before check-in: no refund.',
      'Host cancels an accepted swap: the guest gets a full refund plus 25 bonus credits, paid by the host.',
    ],
  },
  {
    id: 'damage',
    title: 'Damage & disputes',
    icon: 'shield-checkmark-outline',
    body: [
      'Hosts should photograph the home before each stay. Guests should note any existing issues at check-in.',
      'Report damage, cleanliness, safety problems, or no-shows from the swap screen within 72 hours of checkout.',
      'SwapNest support reviews both sides, the messages, and the photos, and may adjust credits between members.',
      'Credits are not insurance. Hosts should confirm their home insurance covers non-paying guests.',
    ],
  },
  {
    id: 'safety',
    title: 'Trust & safety',
    icon: 'lock-closed-outline',
    body: [
      'Verified members have confirmed their identity. Look for the verified badge before accepting a request.',
      'Read reviews from past swaps and prefer members from your circles (friends, coworkers, alumni).',
      'Never pay money outside SwapNest. Swaps are free; anyone asking for rent or a deposit is breaking the rules.',
      'Share exact addresses and door codes in messages only after both sides sign the stay agreement.',
    ],
  },
];
