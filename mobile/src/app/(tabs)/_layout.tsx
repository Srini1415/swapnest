import Ionicons from '@expo/vector-icons/Ionicons';
import * as Haptics from 'expo-haptics';
import { LinearGradient } from 'expo-linear-gradient';
import { router } from 'expo-router';
import { Tabs } from 'expo-router/js-tabs';
import type { ComponentProps } from 'react';
import { Platform, Pressable, StyleSheet, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { SwapNestLogo, useResponsiveLayout } from '@/components/Brand';
import { Avatar, Txt, type IconName } from '@/components/ui';
import { useLoad } from '@/hooks/useLoad';
import { api } from '@/lib/api';
import { useMe } from '@/lib/auth';
import { colors, gradients, radius, shadow, spacing } from '@/lib/theme';
import type { NotificationSummary } from '@/lib/types';

type TabBarProps = Parameters<NonNullable<ComponentProps<typeof Tabs>['tabBar']>>[0];

const PRIMARY_TABS: { name: string; label: string; icon: IconName; active: IconName; isCenter?: boolean }[] = [
  { name: 'index', label: 'Explore', icon: 'compass-outline', active: 'compass' },
  { name: 'swaps', label: 'Swaps', icon: 'swap-horizontal-outline', active: 'swap-horizontal' },
  { name: 'post', label: 'Post', icon: 'add', active: 'add', isCenter: true },
  { name: 'community', label: 'Community', icon: 'people-outline', active: 'people' },
  { name: 'messages', label: 'Messages', icon: 'chatbubble-ellipses-outline', active: 'chatbubble-ellipses' },
];

function DesktopTopNav({
  activeName,
  unread,
}: {
  activeName: string;
  unread: number;
}) {
  const me = useMe();
  const navLinks = [
    { name: 'index', label: 'Explore', href: '/' as const },
    { name: 'swaps', label: 'Swaps', href: '/swaps' as const },
    { name: 'community', label: 'Community', href: '/community' as const },
    { name: 'messages', label: 'Messages', href: '/messages' as const },
  ];
  return (
    <View style={styles.topNavOuter}>
      <View style={styles.topNavInner}>
        <Pressable onPress={() => router.push('/')} accessibilityRole="link" accessibilityLabel="SwapNest Home">
          <SwapNestLogo />
        </Pressable>
        <View style={styles.topNavLinks}>
          {navLinks.map((item) => {
            const focused = activeName === item.name;
            return (
              <Pressable
                key={item.name}
                accessibilityRole="tab"
                accessibilityState={{ selected: focused }}
                onPress={() => router.push(item.href)}
                style={[styles.topNavItem, focused && styles.topNavItemActive]}>
                <Txt v="label" color={focused ? colors.violet : colors.muted}>
                  {item.label}
                </Txt>
              </Pressable>
            );
          })}
        </View>
        <View style={styles.topNavRight}>
          <Pressable
            onPress={() => router.push('/saved')}
            accessibilityLabel="Saved items"
            style={[styles.iconBtn, activeName === 'saved' && { borderColor: colors.violet, backgroundColor: colors.violetSoft }]}>
            <Ionicons
              name={activeName === 'saved' ? 'bookmark' : 'bookmark-outline'}
              size={19}
              color={activeName === 'saved' ? colors.violet : colors.ink}
            />
          </Pressable>
          <Pressable
            onPress={() => router.push('/swaps')}
            accessibilityLabel="Alerts and activity"
            style={styles.iconBtn}>
            <Ionicons name="notifications-outline" size={20} color={colors.ink} />
            {unread > 0 && (
              <View style={styles.badge}>
                <Txt v="caption" color={colors.white} style={{ fontSize: 10 }}>
                  {unread > 9 ? '9+' : unread}
                </Txt>
              </View>
            )}
          </Pressable>
          <Pressable
            onPress={() => router.push('/post')}
            accessibilityRole="button"
            style={(state) => {
              const hovered = (state as { hovered?: boolean }).hovered;
              return [
                styles.createBtnOuter,
                { transform: [{ scale: state.pressed ? 0.96 : hovered ? 1.02 : 1 }] },
              ];
            }}>
            <LinearGradient
              colors={gradients.violetCta}
              start={{ x: 0, y: 0 }}
              end={{ x: 1, y: 1 }}
              style={styles.createBtn}>
              <Ionicons name="add" size={18} color={colors.white} />
              <Txt v="label" color={colors.white}>
                Create Post
              </Txt>
            </LinearGradient>
          </Pressable>
          <Pressable
            onPress={() => router.push('/profile')}
            accessibilityLabel="Profile and account settings">
            <Avatar uri={me.avatar_url} size={36} ring />
          </Pressable>
        </View>
      </View>
    </View>
  );
}

function MobileBottomBar({ state, navigateToTab, unread }: TabBarProps & { unread: number }) {
  const insets = useSafeAreaInsets();
  return (
    <View style={[styles.mobileBarWrap, { paddingBottom: Math.max(insets.bottom, 10) }]}>
      <View style={styles.mobileBar}>
        {PRIMARY_TABS.map((tab) => {
          const routeIdx = state.routes.findIndex((r) => r.name === tab.name);
          if (routeIdx === -1) return null;
          const route = state.routes[routeIdx];
          const focused = state.index === routeIdx;
          if (tab.isCenter) {
            return (
              <Pressable
                key={tab.name}
                accessibilityRole="tab"
                accessibilityState={{ selected: focused }}
                accessibilityLabel="Create Post"
                onPress={() => {
                  if (Platform.OS !== 'web') void Haptics.selectionAsync();
                  navigateToTab(route.key);
                }}
                style={styles.centerPlusWrap}>
                <View style={styles.centerPlus}>
                  <Ionicons name="add" size={26} color={colors.white} />
                </View>
                <Txt v="caption" color={focused ? colors.violet : colors.muted} style={{ textTransform: 'none', letterSpacing: 0 }}>
                  Post
                </Txt>
              </Pressable>
            );
          }
          return (
            <Pressable
              key={tab.name}
              accessibilityRole="tab"
              accessibilityState={{ selected: focused }}
              accessibilityLabel={tab.label}
              onPress={() => {
                if (Platform.OS !== 'web') void Haptics.selectionAsync();
                if (!focused) navigateToTab(route.key);
              }}
              style={styles.mobileTabItem}>
              <View>
                <Ionicons
                  name={focused ? tab.active : tab.icon}
                  size={22}
                  color={focused ? colors.violet : colors.muted}
                />
                {tab.name === 'messages' && unread > 0 && <View style={styles.dotBadge} />}
              </View>
              <Txt
                v="caption"
                color={focused ? colors.violet : colors.muted}
                numberOfLines={1}
                style={{ textTransform: 'none', letterSpacing: 0 }}>
                {tab.label}
              </Txt>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

export default function TabsLayout() {
  const { showTopNav } = useResponsiveLayout();
  const notif = useLoad(() => api.get<NotificationSummary>('/notifications/summary'));
  const unread = notif.data?.unread_count ?? 0;

  return (
    <Tabs
      tabBar={(props) =>
        showTopNav ? null : <MobileBottomBar {...props} unread={unread} />
      }
      screenOptions={{
        headerShown: showTopNav,
        header: ({ route }) => <DesktopTopNav activeName={route.name} unread={unread} />,
        sceneStyle: { backgroundColor: colors.bg },
      }}>
      <Tabs.Screen name="index" />
      <Tabs.Screen name="community" />
      <Tabs.Screen name="post" />
      <Tabs.Screen name="messages" />
      <Tabs.Screen name="saved" />
      <Tabs.Screen name="swaps" />
      <Tabs.Screen name="matches" />
      <Tabs.Screen name="circles" />
      <Tabs.Screen name="profile" />
    </Tabs>
  );
}

const styles = StyleSheet.create({
  topNavOuter: {
    backgroundColor: colors.white,
    borderBottomWidth: 1,
    borderBottomColor: colors.line,
    paddingHorizontal: spacing.xl,
  },
  topNavInner: {
    width: '100%',
    maxWidth: 1312,
    alignSelf: 'center',
    height: 68,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: spacing.lg,
  },
  topNavLinks: { flexDirection: 'row', alignItems: 'center', gap: spacing.xs },
  topNavItem: { paddingHorizontal: 14, paddingVertical: 8, borderRadius: radius.pill },
  topNavItemActive: { backgroundColor: colors.violetSoft },
  topNavRight: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  iconBtn: {
    width: 40,
    height: 40,
    borderRadius: 20,
    borderWidth: 1,
    borderColor: colors.line,
    alignItems: 'center',
    justifyContent: 'center',
  },
  badge: {
    position: 'absolute',
    top: -3,
    right: -3,
    minWidth: 18,
    height: 18,
    borderRadius: 9,
    backgroundColor: colors.violet,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 4,
  },
  createBtnOuter: {
    borderRadius: radius.pill,
    overflow: 'hidden',
    shadowColor: colors.violet,
    shadowOpacity: 0.28,
    shadowRadius: 10,
    shadowOffset: { width: 0, height: 4 },
    elevation: 4,
  },
  createBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: 18,
    height: 40,
    borderRadius: radius.pill,
  },
  mobileBarWrap: {
    position: 'absolute',
    left: 0,
    right: 0,
    bottom: 0,
    backgroundColor: colors.white,
    borderTopWidth: 1,
    borderTopColor: colors.line,
    paddingTop: 6,
    paddingHorizontal: spacing.sm,
  },
  mobileBar: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    justifyContent: 'space-around',
    width: '100%',
    maxWidth: 560,
    alignSelf: 'center',
  },
  mobileTabItem: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    minHeight: 48,
    gap: 3,
  },
  centerPlusWrap: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 2,
    marginTop: -14,
  },
  centerPlus: {
    width: 48,
    height: 48,
    borderRadius: 24,
    backgroundColor: colors.violet,
    alignItems: 'center',
    justifyContent: 'center',
    ...shadow,
    shadowColor: colors.violet,
    shadowOpacity: 0.3,
  },
  dotBadge: {
    position: 'absolute',
    top: -2,
    right: -4,
    width: 8,
    height: 8,
    borderRadius: 4,
    backgroundColor: colors.violet,
  },
});
