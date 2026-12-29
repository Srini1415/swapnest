import Ionicons from '@expo/vector-icons/Ionicons';
import { Pressable, StyleSheet, Text, TextInput, useWindowDimensions, View } from 'react-native';

import { CATEGORY_META, colors, fonts, radius, spacing, type CategoryKey } from '@/lib/theme';
import type { IconName } from './ui';

export function useResponsiveLayout() {
  const { width, fontScale } = useWindowDimensions();
  const isDesktop = width >= 1024;
  const isTablet = width >= 680 && width < 1024;
  const showTopNav = width >= 900;
  let columns = 2;
  if (fontScale >= 1.35 || width < 340) {
    columns = 1;
  } else if (isDesktop) {
    columns = 4;
  } else if (isTablet) {
    columns = 3;
  }
  return { width, fontScale, isDesktop, isTablet, showTopNav, columns, maxWidth: 1312 };
}

export function SwapNestLogo({ compact = false }: { compact?: boolean }) {
  return (
    <View style={styles.logoWrap} accessibilityRole="header" accessibilityLabel="SwapNest">
      <View style={styles.houseBadge}>
        <Ionicons name="home" size={26} color={colors.violet} />
        <Ionicons name="heart" size={10} color={colors.white} style={styles.houseHeart} />
      </View>
      {!compact && (
        <Text style={styles.wordmark}>
          <Text style={{ color: colors.ink }}>Swap</Text>
          <Text style={{ color: colors.violet }}>Nest</Text>
        </Text>
      )}
    </View>
  );
}

export function VerifiedPill({ verified, compact = false }: { verified?: boolean; compact?: boolean }) {
  if (!verified) return null;
  return (
    <View style={styles.verifiedPill} accessibilityLabel="Email verified member">
      <Ionicons name="mail-open-outline" size={compact ? 11 : 12} color={colors.giveawayFg} />
      <Text style={styles.verifiedText}>{compact ? 'Email verified' : 'Email verified'}</Text>
    </View>
  );
}

export function CategoryBadge({ category, compact = false }: { category: CategoryKey; compact?: boolean }) {
  const meta = CATEGORY_META[category] ?? CATEGORY_META.giveaway;
  return (
    <View
      style={[styles.catBadge, { backgroundColor: meta.bg }]}
      accessibilityLabel={`Category: ${meta.label}`}>
      <Ionicons name={meta.icon as IconName} size={13} color={meta.fg} />
      <Text style={[styles.catText, { color: meta.fg }]} numberOfLines={1}>
        {compact ? meta.shortLabel : meta.label}
      </Text>
    </View>
  );
}

export function SearchBar({
  value,
  onChangeText,
  onSubmit,
  placeholder = 'Search help, free items, swaps, or homes nearby...',
}: {
  value: string;
  onChangeText: (v: string) => void;
  onSubmit?: () => void;
  placeholder?: string;
}) {
  return (
    <View style={styles.searchWrap}>
      <Ionicons name="search-outline" size={20} color={colors.muted} />
      <TextInput
        value={value}
        onChangeText={onChangeText}
        onSubmitEditing={onSubmit}
        placeholder={placeholder}
        placeholderTextColor={colors.faint}
        returnKeyType="search"
        accessibilityLabel="Search neighborhood listings"
        style={styles.searchInput}
      />
      {value.length > 0 && (
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="Clear search"
          hitSlop={10}
          onPress={() => onChangeText('')}
          style={styles.clearBtn}>
          <Ionicons name="close-circle" size={20} color={colors.muted} />
        </Pressable>
      )}
    </View>
  );
}

export function NeighborhoodIllustration({ compact = false }: { compact?: boolean }) {
  if (compact) return null;
  return (
    <View style={styles.illusWrap} accessible={false}>
      <View style={styles.illusSun} />
      <View style={styles.illusRow}>
        <View style={[styles.illusHouse, { backgroundColor: '#FFFFFF' }]}>
          <View style={[styles.illusRoof, { backgroundColor: colors.violet }]} />
          <Ionicons name="gift-outline" size={18} color={colors.giveawayFg} />
        </View>
        <View style={[styles.illusHouse, styles.illusHouseTall, { backgroundColor: '#FFFFFF' }]}>
          <View style={[styles.illusRoof, { backgroundColor: colors.ink }]} />
          <Ionicons name="heart" size={20} color={colors.violet} />
        </View>
        <View style={[styles.illusHouse, { backgroundColor: '#FFFFFF' }]}>
          <View style={[styles.illusRoof, { backgroundColor: colors.helpOfferFg }]} />
          <Ionicons name="construct-outline" size={18} color={colors.borrowFg} />
        </View>
      </View>
      <View style={styles.illusGround} />
    </View>
  );
}

const styles = StyleSheet.create({
  logoWrap: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  houseBadge: {
    width: 36,
    height: 36,
    borderRadius: 11,
    backgroundColor: colors.violetSoft,
    alignItems: 'center',
    justifyContent: 'center',
  },
  houseHeart: { position: 'absolute', top: 15 },
  wordmark: { fontFamily: fonts.extrabold, fontSize: 20, letterSpacing: -0.5 },
  verifiedPill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 3,
    backgroundColor: colors.giveawayBg,
    paddingHorizontal: 7,
    paddingVertical: 2,
    borderRadius: radius.pill,
  },
  verifiedText: { fontFamily: fonts.semibold, fontSize: 11, color: colors.giveawayFg },
  catBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: radius.pill,
    alignSelf: 'flex-start',
  },
  catText: { fontFamily: fonts.semibold, fontSize: 12, lineHeight: 16 },
  searchWrap: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
    backgroundColor: colors.white,
    borderWidth: 1,
    borderColor: colors.line,
    borderRadius: radius.pill,
    paddingHorizontal: spacing.lg,
    minHeight: 48,
  },
  searchInput: {
    flex: 1,
    fontFamily: fonts.medium,
    fontSize: 15,
    color: colors.ink,
    paddingVertical: 10,
  },
  clearBtn: { padding: 4, minWidth: 32, minHeight: 32, alignItems: 'center', justifyContent: 'center' },
  illusWrap: {
    width: 176,
    height: 112,
    borderRadius: radius.lg,
    backgroundColor: 'rgba(255,255,255,0.55)',
    borderWidth: 1,
    borderColor: 'rgba(38,32,60,0.08)',
    padding: spacing.md,
    justifyContent: 'flex-end',
    overflow: 'hidden',
  },
  illusSun: {
    position: 'absolute',
    top: 10,
    right: 14,
    width: 24,
    height: 24,
    borderRadius: 12,
    backgroundColor: colors.borrowBg,
  },
  illusRow: { flexDirection: 'row', alignItems: 'flex-end', justifyContent: 'center', gap: 8, zIndex: 1 },
  illusHouse: {
    width: 42,
    height: 46,
    borderRadius: 10,
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 1,
    borderColor: colors.line,
    overflow: 'hidden',
  },
  illusHouseTall: { width: 48, height: 60 },
  illusRoof: { position: 'absolute', top: 0, left: 0, right: 0, height: 10 },
  illusGround: { height: 6, borderRadius: 3, backgroundColor: colors.giveawayBg, marginTop: 6 },
});
