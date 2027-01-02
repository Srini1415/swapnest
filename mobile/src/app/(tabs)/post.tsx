import Ionicons from '@expo/vector-icons/Ionicons';
import { router } from 'expo-router';
import { Pressable, StyleSheet, View } from 'react-native';

import { CategoryBadge, useResponsiveLayout } from '@/components/Brand';
import { Card, Row, Screen, Txt, type IconName } from '@/components/ui';
import { colors, radius, spacing, type CategoryKey } from '@/lib/theme';

const POST_OPTIONS: {
  key: CategoryKey;
  title: string;
  desc: string;
  badge: string;
  icon: IconName;
  href: string;
}[] = [
  {
    key: 'help_request',
    title: 'Ask for neighbor help',
    desc: 'Moving a sofa, yard work, quick handyman help — free & capacity-limited.',
    badge: 'Free · 0 credits',
    icon: 'hand-left-outline',
    href: '/community/new?type=help_request',
  },
  {
    key: 'giveaway',
    title: 'Give away an item',
    desc: 'Pass along furniture, plants, books, or gear to a nearby neighbor.',
    badge: 'Free · 0 credits',
    icon: 'gift-outline',
    href: '/community/new?type=giveaway',
  },
  {
    key: 'swap',
    title: 'Swap an item',
    desc: 'Trade an item you have for something you need locally.',
    badge: 'Free · 0 credits',
    icon: 'swap-horizontal-outline',
    href: '/community/new?type=swap',
  },
  {
    key: 'borrow',
    title: 'Borrow a tool or item',
    desc: 'Ask to borrow a drill, ladder, camping gear, or kitchen equipment.',
    badge: 'Free · 0 credits',
    icon: 'construct-outline',
    href: '/community/new?type=borrow',
  },
  {
    key: 'lend',
    title: 'Lend a tool or item',
    desc: 'Offer tools, ladders, or gear for neighbors to borrow and return.',
    badge: 'Free · 0 credits',
    icon: 'build-outline',
    href: '/community/new?type=lend',
  },
  {
    key: 'help_offer',
    title: 'Offer help nearby',
    desc: 'Share a skill or lend a hand on weekends in your neighborhood.',
    badge: 'Free · 0 credits',
    icon: 'heart-outline',
    href: '/community/new?type=help_offer',
  },
  {
    key: 'home',
    title: 'List a home for exchange',
    desc: 'Share your home dates to earn and spend home-exchange credits.',
    badge: 'Uses home credits',
    icon: 'home-outline',
    href: '/listing/new',
  },
];

export default function PostTab() {
  const { isDesktop } = useResponsiveLayout();
  return (
    <Screen>
      <View style={{ gap: 6, paddingTop: 8 }}>
        <Txt v="h1">Create a post</Txt>
        <Txt color={colors.muted}>
          Choose what you want to share nearby. Exact street addresses and contact info stay private.
        </Txt>
      </View>

      <View style={[styles.grid, isDesktop && styles.gridDesktop]}>
        {POST_OPTIONS.map((opt) => (
          <Pressable
            key={opt.key}
            accessibilityRole="button"
            onPress={() => router.push(opt.href as never)}
            style={({ pressed }) => [
              styles.optionCard,
              isDesktop && styles.optionCardDesktop,
              pressed && { opacity: 0.9 },
            ]}>
            <Row style={{ justifyContent: 'space-between' }}>
              <CategoryBadge category={opt.key} />
              <Txt v="caption" color={colors.muted} style={{ textTransform: 'none' }}>
                {opt.badge}
              </Txt>
            </Row>
            <Txt v="h3">{opt.title}</Txt>
            <Txt v="small" color={colors.muted}>
              {opt.desc}
            </Txt>
            <Row gap={6} style={{ marginTop: 'auto', paddingTop: 4 }}>
              <Txt v="label" color={colors.violet}>
                Continue
              </Txt>
              <Ionicons name="arrow-forward" size={15} color={colors.violet} />
            </Row>
          </Pressable>
        ))}
      </View>

      <Card style={{ backgroundColor: colors.surface, gap: 6 }}>
        <Row gap={8}>
          <Ionicons name="shield-checkmark-outline" size={18} color={colors.violet} />
          <Txt v="label">Neighborhood safety reminder</Txt>
        </Row>
        <Txt v="small" color={colors.muted}>
          Community posts are always free (no cash, Venmo, or paid ads) and never change your home-exchange credit balance.
        </Txt>
      </Card>
    </Screen>
  );
}

const styles = StyleSheet.create({
  grid: { gap: spacing.md },
  gridDesktop: { flexDirection: 'row', flexWrap: 'wrap' },
  optionCard: {
    backgroundColor: colors.white,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.line,
    padding: spacing.lg,
    gap: 8,
  },
  optionCardDesktop: { width: '48.8%' },
});
