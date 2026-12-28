import Ionicons from '@expo/vector-icons/Ionicons';
import { Image } from 'expo-image';
import { router, useFocusEffect } from 'expo-router';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  FlatList,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import {
  CategoryBadge,
  NeighborhoodIllustration,
  SearchBar,
  SwapNestLogo,
  useResponsiveLayout,
} from '@/components/Brand';
import { Avatar, Button, Empty, ErrorNote, Loading, Row, Txt, type IconName } from '@/components/ui';
import { API_URL, api, qs } from '@/lib/api';
import { useMe } from '@/lib/auth';
import { CATEGORY_META, colors, fonts, radius, shadow, spacing, type CategoryKey } from '@/lib/theme';
import type { CommunityListing, NotificationSummary, SearchResult } from '@/lib/types';

type FeedFilter = 'all' | CategoryKey;

type FeedCardItem =
  | { kind: 'community'; id: string; data: CommunityListing }
  | { kind: 'home'; id: string; data: SearchResult };

const NEIGHBORHOODS = ['All Charlotte', 'South End', 'NoDa', 'Dilworth', 'Plaza Midwood', 'Myers Park'];

const FILTERS: { key: FeedFilter; label: string; icon: IconName }[] = [
  { key: 'all', label: 'All Nearby', icon: 'sparkles-outline' },
  { key: 'giveaway', label: 'Giveaways', icon: 'gift-outline' },
  { key: 'help_request', label: 'Need Help', icon: 'hand-left-outline' },
  { key: 'swap', label: 'Swaps', icon: 'swap-horizontal-outline' },
  { key: 'home', label: 'Homes', icon: 'home-outline' },
  { key: 'borrow', label: 'Borrow/Lend', icon: 'construct-outline' },
  { key: 'help_offer', label: 'Offer Help', icon: 'heart-outline' },
];

const PAGE_SIZE = 20;

export default function Explore() {
  const me = useMe();
  const insets = useSafeAreaInsets();
  const { columns, showTopNav, isDesktop, maxWidth } = useResponsiveLayout();

  const [rawSearch, setRawSearch] = useState('');
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState<FeedFilter>('all');
  const [neighborhood, setNeighborhood] = useState('All Charlotte');
  const [showAreaPicker, setShowAreaPicker] = useState(false);

  const [community, setCommunity] = useState<CommunityListing[]>([]);
  const [homes, setHomes] = useState<SearchResult[]>([]);
  const [unread, setUnread] = useState(0);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [offset, setOffset] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const reqIdRef = useRef(0);

  // Debounced search (250ms)
  useEffect(() => {
    const t = setTimeout(() => setSearch(rawSearch.trim()), 250);
    return () => clearTimeout(t);
  }, [rawSearch]);

  const loadFeed = useCallback(
    async (isRefresh = false, nextOffset = 0) => {
      const myReq = ++reqIdRef.current;
      if (isRefresh) setRefreshing(true);
      else if (nextOffset === 0) setLoading(true);
      setError(null);
      try {
        const listingType =
          filter === 'all' || filter === 'home'
            ? undefined
            : filter === 'borrow'
              ? 'borrow,lend'
              : filter;
        const area = neighborhood === 'All Charlotte' ? undefined : neighborhood;

        const [commData, homeData, notifData] = await Promise.all([
          filter === 'home'
            ? Promise.resolve<CommunityListing[]>([])
            : api.get<CommunityListing[]>(
                `/community/listings${qs({
                  neighborhood: area,
                  listing_type: listingType,
                  q: search || undefined,
                  offset: nextOffset,
                  limit: PAGE_SIZE,
                })}`,
              ),
          filter === 'all' || filter === 'home'
            ? api.get<SearchResult[]>(
                `/search${qs({ city: search || undefined })}`,
              )
            : Promise.resolve<SearchResult[]>([]),
          api
            .get<NotificationSummary>('/notifications/summary')
            .catch(() => null),
        ]);

        if (myReq !== reqIdRef.current) return;
        setCommunity((prev) => (nextOffset === 0 ? commData : [...prev, ...commData]));
        setHasMore(commData.length === PAGE_SIZE);
        setOffset(nextOffset);
        if (nextOffset === 0) setHomes(homeData);
        if (notifData) setUnread(notifData.unread_count);
      } catch (e) {
        if (myReq !== reqIdRef.current) return;
        setError(e instanceof Error ? e.message : 'Unable to load nearby posts');
      } finally {
        if (myReq === reqIdRef.current) {
          setLoading(false);
          setRefreshing(false);
        }
      }
    },
    [filter, neighborhood, search],
  );

  useFocusEffect(
    useCallback(() => {
      void loadFeed(false, 0);
    }, [loadFeed]),
  );

  const items = useMemo<FeedCardItem[]>(() => {
    const out: FeedCardItem[] = [];
    for (const c of community) out.push({ kind: 'community', id: `c-${c.id}`, data: c });
    for (const h of homes) out.push({ kind: 'home', id: `h-${h.home.id}`, data: h });
    return out;
  }, [community, homes]);

  const toggleLike = async (listing: CommunityListing) => {
    try {
      const res = await api.post<{ liked: boolean; like_count: number }>('/likes/toggle', {
        target_type: 'community',
        target_id: listing.id,
      });
      setCommunity((prev) =>
        prev.map((c) =>
          c.id === listing.id ? { ...c, liked_by_me: res.liked, like_count: res.like_count } : c,
        ),
      );
    } catch {
      // ignore transient error
    }
  };

  const toggleSave = async (listing: CommunityListing) => {
    try {
      if (listing.saved_by_me) {
        await api.del(`/saves/community/${listing.id}`);
      } else {
        await api.post('/saves', { target_type: 'community', target_id: listing.id });
      }
      setCommunity((prev) =>
        prev.map((c) => (c.id === listing.id ? { ...c, saved_by_me: !c.saved_by_me } : c)),
      );
    } catch {
      // ignore transient error
    }
  };

  const isSearching = rawSearch.trim().length > 0;

  const header = (
    <View style={[styles.container, { maxWidth }]}>
      {!showTopNav && (
        <View style={[styles.mobileHeader, { paddingTop: Math.max(insets.top, 8) + 6 }]}>
          <SwapNestLogo />
          <Row gap={8}>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={`Neighborhood: ${neighborhood}`}
              onPress={() => setShowAreaPicker((v) => !v)}
              style={styles.areaPill}>
              <Ionicons name="location-outline" size={14} color={colors.violet} />
              <Txt v="small" color={colors.ink} numberOfLines={1} style={{ maxWidth: 100 }}>
                {neighborhood === 'All Charlotte' ? 'Charlotte' : neighborhood}
              </Txt>
              <Ionicons name="chevron-down" size={13} color={colors.muted} />
            </Pressable>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel="My Activity and alerts"
              onPress={() => router.push('/swaps')}
              style={styles.iconBtn}>
              <Ionicons name="notifications-outline" size={19} color={colors.ink} />
              {unread > 0 && <View style={styles.unreadDot} />}
            </Pressable>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel="Profile"
              onPress={() => router.push('/profile')}>
              <Avatar uri={me.avatar_url} size={36} />
            </Pressable>
          </Row>
        </View>
      )}

      {showAreaPicker && (
        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          contentContainerStyle={{ gap: 8, paddingVertical: 6 }}>
          {NEIGHBORHOODS.map((n) => {
            const active = neighborhood === n;
            return (
              <Pressable
                key={n}
                onPress={() => {
                  setNeighborhood(n);
                  setShowAreaPicker(false);
                }}
                style={[styles.filterPill, active && styles.filterPillActive]}>
                <Txt v="label" color={active ? colors.white : colors.ink}>
                  {n}
                </Txt>
              </Pressable>
            );
          })}
        </ScrollView>
      )}

      {/* Warm Peach Welcome Banner — compacts cleanly while searching */}
      <View style={[styles.banner, isSearching && styles.bannerCompact]}>
        <View style={styles.bannerTop}>
          <View style={{ flex: 1, gap: 6 }}>
            {!isSearching && (
              <Row gap={8} style={{ flexWrap: 'wrap' }}>
                <Pressable onPress={() => router.push('/swaps')} style={styles.quickPill}>
                  <Ionicons name="pulse-outline" size={14} color={colors.violet} />
                  <Txt v="small" color={colors.ink}>
                    My Activity
                  </Txt>
                </Pressable>
                <Pressable onPress={() => router.push('/credits')} style={styles.quickPill}>
                  <Ionicons name="sparkles-outline" size={14} color={colors.violet} />
                  <Txt v="small" color={colors.ink}>
                    {me.credits} home credits
                  </Txt>
                </Pressable>
              </Row>
            )}
            <Text style={[styles.heroTitle, isSearching && styles.heroTitleCompact]}>
              Good things happen <Text style={{ color: colors.violet }}>nearby.</Text>
            </Text>
            {!isSearching && (
              <Txt v="small" color={colors.ink} style={{ opacity: 0.8 }}>
                Free neighbor help, giveaways, swaps &amp; home stays in {neighborhood}.
              </Txt>
            )}
          </View>
          {isDesktop && !isSearching && <NeighborhoodIllustration />}
        </View>
        <SearchBar value={rawSearch} onChangeText={setRawSearch} />
      </View>

      {/* Category Filter Strip (icon + label, never color alone) */}
      <ScrollView
        horizontal
        showsHorizontalScrollIndicator={false}
        contentContainerStyle={{ gap: 8, paddingVertical: 4 }}>
        {FILTERS.map((f) => {
          const active = filter === f.key;
          const catMeta = f.key !== 'all' ? CATEGORY_META[f.key] : null;
          return (
            <Pressable
              key={f.key}
              accessibilityRole="button"
              accessibilityState={{ selected: active }}
              onPress={() => setFilter(f.key)}
              style={[
                styles.filterPill,
                active
                  ? { backgroundColor: colors.violet, borderColor: colors.violet }
                  : catMeta
                    ? { backgroundColor: catMeta.bg, borderColor: 'transparent' }
                    : undefined,
              ]}>
              <Ionicons
                name={f.icon}
                size={15}
                color={active ? colors.white : catMeta ? catMeta.fg : colors.ink}
              />
              <Txt v="label" color={active ? colors.white : catMeta ? catMeta.fg : colors.ink}>
                {f.label}
              </Txt>
            </Pressable>
          );
        })}
      </ScrollView>

      <Row style={{ justifyContent: 'space-between', paddingTop: 4, flexWrap: 'wrap', gap: 8 }}>
        <Txt v="h3">
          {search ? `Results for “${search}”` : 'Happening around you'}
        </Txt>
        <Row gap={10}>
          {showTopNav && (
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={`Neighborhood: ${neighborhood}`}
              onPress={() => setShowAreaPicker((v) => !v)}
              style={styles.areaPill}>
              <Ionicons name="location-outline" size={14} color={colors.violet} />
              <Txt v="small" color={colors.ink} numberOfLines={1}>
                {neighborhood}
              </Txt>
              <Ionicons name="chevron-down" size={13} color={colors.muted} />
            </Pressable>
          )}
          <Txt v="small" color={colors.muted}>
            {items.length} {items.length === 1 ? 'post' : 'posts'}
          </Txt>
        </Row>
      </Row>

      <ErrorNote text={error} />
      {error && <Button small variant="outline" title="Retry" onPress={() => void loadFeed(true, 0)} />}
    </View>
  );

  const renderItem = ({ item }: { item: FeedCardItem }) => {
    if (item.kind === 'community') {
      const c = item.data;
      const catKey = c.listing_type as CategoryKey;
      return (
        <View style={[styles.gridCell, { flex: 1 / columns }]}>
          <View style={styles.postCard}>
            <Pressable
              accessibilityRole="link"
              accessibilityLabel={`Open ${c.title}`}
              onPress={() => router.push(`/community/${c.id}`)}
              style={({ pressed }) => [pressed && { opacity: 0.92 }]}>
              {c.photos?.[0] ? (
                <Image
                  source={{ uri: c.photos[0].startsWith('/') ? `${API_URL}${c.photos[0]}` : c.photos[0] }}
                  style={styles.cardThumb}
                  contentFit="cover"
                  transition={150}
                />
              ) : (
                <View style={[styles.cardThumbPlaceholder, { backgroundColor: CATEGORY_META[catKey]?.bg ?? colors.surface }]}>
                  <Ionicons
                    name={(CATEGORY_META[catKey]?.icon ?? 'heart-outline') as IconName}
                    size={28}
                    color={CATEGORY_META[catKey]?.fg ?? colors.violet}
                  />
                </View>
              )}
            </Pressable>
            <View style={styles.cardBody}>
              <Row style={{ justifyContent: 'space-between' }}>
                <CategoryBadge category={catKey} compact />
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel={c.saved_by_me ? 'Remove bookmark' : 'Save post'}
                  hitSlop={8}
                  onPress={() => void toggleSave(c)}>
                  <Ionicons
                    name={c.saved_by_me ? 'bookmark' : 'bookmark-outline'}
                    size={18}
                    color={c.saved_by_me ? colors.violet : colors.muted}
                  />
                </Pressable>
              </Row>
              <Pressable
                accessibilityRole="link"
                onPress={() => router.push(`/community/${c.id}`)}
                style={{ gap: 4 }}>
                <Txt v="h3" numberOfLines={2}>
                  {c.title}
                </Txt>
                <Txt v="small" color={colors.muted} numberOfLines={2}>
                  {c.description}
                </Txt>
              </Pressable>
              <View style={styles.cardMeta}>
                <Txt v="caption" color={colors.muted} numberOfLines={1} style={{ textTransform: 'none', flex: 1 }}>
                  {c.neighborhood || c.city} · Free
                </Txt>
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel={c.liked_by_me ? 'Unlike' : 'Like'}
                  hitSlop={8}
                  onPress={() => void toggleLike(c)}
                  style={styles.likeBtn}>
                  <Ionicons
                    name={c.liked_by_me ? 'heart' : 'heart-outline'}
                    size={15}
                    color={c.liked_by_me ? colors.helpReqFg : colors.muted}
                  />
                  <Txt v="caption" color={colors.muted} style={{ textTransform: 'none' }}>
                    {c.like_count ?? 0}
                  </Txt>
                </Pressable>
              </View>
            </View>
          </View>
        </View>
      );
    }

    const r = item.data;
    return (
      <View style={[styles.gridCell, { flex: 1 / columns }]}>
        <Pressable
          accessibilityRole="button"
          onPress={() =>
            router.push({ pathname: '/home/[id]', params: { id: r.home.id, nights: r.nights, start: r.start } })
          }
          style={({ pressed }) => [styles.postCard, pressed && { opacity: 0.92 }]}>
          <Image
            source={r.home.photo ? { uri: r.home.photo } : undefined}
            style={styles.cardThumb}
            contentFit="cover"
            transition={150}
          />
          <View style={styles.cardBody}>
            <CategoryBadge category="home" compact />
            <Txt v="h3" numberOfLines={2}>
              {r.home.title}
            </Txt>
            <Txt v="small" color={colors.muted} numberOfLines={1}>
              {r.home.city}, {r.home.state} · {r.nights} nights
            </Txt>
            <View style={styles.cardMeta}>
              <Txt v="caption" color={colors.violet} style={{ textTransform: 'none' }}>
                {r.total_credits} credits
              </Txt>
              <Txt v="caption" color={colors.muted} style={{ textTransform: 'none' }}>
                Sleeps {r.home.sleeps}
              </Txt>
            </View>
          </View>
        </Pressable>
      </View>
    );
  };

  return (
    <View style={{ flex: 1, backgroundColor: colors.bg }}>
      <FlatList
        key={`cols-${columns}`}
        data={loading ? [] : items}
        numColumns={columns}
        keyExtractor={(item) => item.id}
        renderItem={renderItem}
        ListHeaderComponent={header}
        ListEmptyComponent={
          loading ? (
            <Loading />
          ) : (
            <View style={[styles.container, { maxWidth }]}>
              <Empty
                icon="compass-outline"
                title="No nearby posts match"
                body="Try clearing your search or share a free help request, giveaway, swap, or home stay.">
                <Button title="Create Post" icon="add" onPress={() => router.push('/post')} />
              </Empty>
            </View>
          )
        }
        ListFooterComponent={
          hasMore ? (
            <View style={[styles.container, { maxWidth, alignItems: 'center', paddingTop: 12 }]}>
              <Button
                small
                variant="outline"
                title="Load more nearby posts"
                onPress={() => void loadFeed(false, offset + PAGE_SIZE)}
              />
            </View>
          ) : undefined
        }
        contentContainerStyle={{ paddingBottom: showTopNav ? 48 : 110, paddingHorizontal: spacing.lg }}
        columnWrapperStyle={
          columns > 1 ? { maxWidth, width: '100%', alignSelf: 'center', gap: spacing.md } : undefined
        }
        refreshControl={
          <RefreshControl
            refreshing={refreshing}
            onRefresh={() => void loadFeed(true, 0)}
            tintColor={colors.violet}
          />
        }
        keyboardShouldPersistTaps="handled"
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { width: '100%', alignSelf: 'center', gap: spacing.md, marginBottom: spacing.md },
  mobileHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: spacing.sm,
  },
  areaPill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    paddingHorizontal: 10,
    height: 36,
    borderRadius: radius.pill,
    borderWidth: 1,
    borderColor: colors.line,
    backgroundColor: colors.surface,
  },
  iconBtn: {
    width: 36,
    height: 36,
    borderRadius: 18,
    borderWidth: 1,
    borderColor: colors.line,
    alignItems: 'center',
    justifyContent: 'center',
  },
  unreadDot: {
    position: 'absolute',
    top: 7,
    right: 8,
    width: 7,
    height: 7,
    borderRadius: 4,
    backgroundColor: colors.violet,
  },
  banner: {
    backgroundColor: colors.peach,
    borderRadius: radius.xl,
    padding: spacing.xl,
    gap: spacing.md,
  },
  bannerCompact: {
    padding: spacing.md,
    gap: spacing.sm,
  },
  bannerTop: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: spacing.lg,
  },
  quickPill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    backgroundColor: 'rgba(255,255,255,0.82)',
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: radius.pill,
  },
  heroTitle: {
    fontFamily: fonts.extrabold,
    fontSize: 30,
    lineHeight: 36,
    letterSpacing: -0.6,
    color: colors.ink,
  },
  heroTitleCompact: {
    fontSize: 20,
    lineHeight: 26,
  },
  filterPill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: 14,
    height: 38,
    borderRadius: radius.pill,
    borderWidth: 1,
    borderColor: colors.line,
    backgroundColor: colors.white,
  },
  filterPillActive: {
    backgroundColor: colors.violet,
    borderColor: colors.violet,
  },
  gridCell: {
    marginBottom: spacing.md,
    maxWidth: 1312,
    alignSelf: 'center',
    width: '100%',
  },
  postCard: {
    backgroundColor: colors.white,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.line,
    overflow: 'hidden',
    ...shadow,
    flex: 1,
  },
  cardThumb: { width: '100%', height: 144, backgroundColor: colors.surface },
  cardThumbPlaceholder: {
    width: '100%',
    height: 112,
    alignItems: 'center',
    justifyContent: 'center',
  },
  cardBody: { padding: spacing.md, gap: 6, flex: 1 },
  cardMeta: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginTop: 'auto',
    paddingTop: 6,
    borderTopWidth: 1,
    borderTopColor: colors.line,
  },
  likeBtn: { flexDirection: 'row', alignItems: 'center', gap: 4, paddingVertical: 2 },
});
