export const colors = {
  // Lightweight neighborhood palette
  bg: '#FFFFFF',
  surface: '#F8F7FB',
  card: '#FFFFFF',
  ink: '#26203C',
  muted: '#6C6779',
  faint: '#9B95A8',
  line: '#E8E6EE',

  // Primary & warm welcome accents
  violet: '#6935DF',
  violetDark: '#5223BE',
  violetSoft: '#EFE3FF',
  peach: '#FFDBBD',
  peachSoft: '#FFF2E6',

  // Category tokens (always paired with icon + text label)
  giveawayBg: '#DAF7E7',
  giveawayFg: '#096849',
  helpReqBg: '#FFE1E5',
  helpReqFg: '#AD254C',
  swapBg: '#E0ECFF',
  swapFg: '#194EB4',
  homeBg: '#EFE3FF',
  homeFg: '#7133B4',
  borrowBg: '#FFF0C7',
  borrowFg: '#935000',
  helpOfferBg: '#D5F6F5',
  helpOfferFg: '#086261',

  // Semantic & backwards-compatible aliases
  teal: '#6935DF',
  tealDark: '#5223BE',
  tealSoft: '#EFE3FF',
  orange: '#6935DF',
  orangeSoft: '#EFE3FF',
  gold: '#935000',
  goldSoft: '#FFF0C7',
  red: '#AD254C',
  redSoft: '#FFE1E5',
  emerald: '#10B981',
  danger: '#DC2626',
  white: '#FFFFFF',
};

export const spacing = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 24,
  xxl: 32,
};

export const fonts = {
  regular: 'PlusJakartaSans_400Regular',
  medium: 'PlusJakartaSans_500Medium',
  semibold: 'PlusJakartaSans_600SemiBold',
  bold: 'PlusJakartaSans_700Bold',
  extrabold: 'PlusJakartaSans_800ExtraBold',
};

export const radius = { sm: 8, md: 12, lg: 16, xl: 24, pill: 999 };

export const gradients = {
  heroPeach: ['#FFF1E3', '#FFDBBD', '#FDE4FF'] as const,
  violetCta: ['#7B4BFF', '#6935DF', '#5223BE'] as const,
  violetSoft: ['#F7F2FF', '#EFE3FF'] as const,
  cardScrim: ['rgba(38,32,60,0)', 'rgba(38,32,60,0.42)'] as const,
};

export const shadow = {
  shadowColor: '#26203C',
  shadowOpacity: 0.06,
  shadowRadius: 12,
  shadowOffset: { width: 0, height: 4 },
  elevation: 2,
};

export type CategoryKey = 'giveaway' | 'help_request' | 'swap' | 'home' | 'borrow' | 'lend' | 'help_offer';

export const CATEGORY_META: Record<
  CategoryKey,
  { label: string; shortLabel: string; bg: string; fg: string; icon: string }
> = {
  giveaway: { label: 'Free Giveaway', shortLabel: 'Giveaway', bg: colors.giveawayBg, fg: colors.giveawayFg, icon: 'gift-outline' },
  help_request: { label: 'Help Request', shortLabel: 'Need Help', bg: colors.helpReqBg, fg: colors.helpReqFg, icon: 'hand-left-outline' },
  swap: { label: 'Item Swap', shortLabel: 'Swap', bg: colors.swapBg, fg: colors.swapFg, icon: 'swap-horizontal-outline' },
  home: { label: 'Home Exchange', shortLabel: 'Homes', bg: colors.homeBg, fg: colors.homeFg, icon: 'home-outline' },
  borrow: { label: 'Borrow', shortLabel: 'Borrow', bg: colors.borrowBg, fg: colors.borrowFg, icon: 'construct-outline' },
  lend: { label: 'Lend', shortLabel: 'Lend', bg: colors.borrowBg, fg: colors.borrowFg, icon: 'hammer-outline' },
  help_offer: { label: 'Help Offer', shortLabel: 'Offer Help', bg: colors.helpOfferBg, fg: colors.helpOfferFg, icon: 'heart-outline' },
};
