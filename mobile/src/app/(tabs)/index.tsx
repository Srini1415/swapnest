import Ionicons from '@expo/vector-icons/Ionicons';
import { Image } from 'expo-image';
import { LinearGradient } from 'expo-linear-gradient';
import { router, useFocusEffect } from 'expo-router';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  FlatList,
  Platform,
  Pressable,
  RefreshControl,
  ScrollView,
  Share,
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
  VerifiedPill,
  useResponsiveLayout,
} from '@/components/Brand';
import { Avatar, Button, Empty, ErrorNote, Row, SkeletonGrid, Txt, type IconName } from '@/components/ui';
import { API_URL, api, qs } from '@/lib/api';
import { useMe } from '@/lib/auth';
import { notify } from '@/lib/notify';
import { CATEGORY_META, colors, fonts, gradients, radius, shadow, spacing, type CategoryKey } from '@/lib/theme';
import type { CommunityListing, NotificationSummary, SearchResult } from '@/lib/types';

type FeedFilter = 'all' | CategoryKey;

const TRENDING_SHORTCUTS: { label: string; icon: IconName; filter: FeedFilter; tintBg: string; tintFg: string }[] = [
  { label: 'Free giveaways', icon: 'gift-outline', filter: 'giveaway', tintBg: colors.giveawayBg, tintFg: colors.giveawayFg },
  { label: 'Borrow & lend', icon: 'construct-outline', filter: 'borrow', tintBg: colors.borrowBg, tintFg: colors.borrowFg },
  { label: 'Neighbor help', icon: 'hand-left-outline', filter: 'help_request', tintBg: colors.helpReqBg, tintFg: colors.helpReqFg },
  { label: 'Local swaps', icon: 'swap-horizontal-outline', filter: 'swap', tintBg: colors.swapBg, tintFg: colors.swapFg },
  { label: 'Available homes', icon: 'home-outline', filter: 'home', tintBg: colors.homeBg, tintFg: colors.homeFg },
];

type LocationFilter =
  | { mode: 'everywhere'; label: 'Everywhere' }
  | { mode: 'city'; label: string }
  | { mode: 'neighborhood'; label: string; city: string };

type FeedCardItem =
  | { kind: 'community'; id: string; data: CommunityListing }
  | { kind: 'home'; id: string; data: SearchResult };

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
  const [selectedLocation, setSelectedLocation] = useState<{
    forUserKey: string;
    filter: LocationFilter;
  } | null>(null);
  const [knownNeighborhoods, setKnownNeighborhoods] = useState<{ name: string; city: string }[]>([]);
  const [locating, setLocating] = useState(false);
  const [showAreaPicker, setShowAreaPicker] = useState(false);

  const userLocationKey = `${me.id}:${me.city?.trim() ?? ''}`;
  const locationFilter: LocationFilter = useMemo(() => {
    if (selectedLocation && selectedLocation.forUserKey === userLocationKey) {
      return selectedLocation.filter;
    }
    const savedCity = me.city?.trim();
    return savedCity ? { mode: 'city', label: savedCity } : { mode: 'everywhere', label: 'Everywhere' };
  }, [me.city, selectedLocation, userLocationKey]);

  const setLocationFilter = useCallback(
    (next: LocationFilter) => setSelectedLocation({ forUserKey: userLocationKey, filter: next }),
    [userLocationKey],
  );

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
        const cityParam =
          locationFilter.mode === 'city'
            ? locationFilter.label
            : locationFilter.mode === 'neighborhood'
              ? locationFilter.city
              : undefined;
        const areaParam = locationFilter.mode === 'neighborhood' ? locationFilter.label : undefined;

        const [commData, homeData, notifData] = await Promise.all([
          filter === 'home'
            ? Promise.resolve<CommunityListing[]>([])
            : api.get<CommunityListing[]>(
                `/community/listings${qs({
                  city: cityParam,
                  neighborhood: areaParam,
                  listing_type: listingType,
                  q: search || undefined,
                  offset: nextOffset,
                  limit: PAGE_SIZE,
                })}`,
              ),
          filter === 'all' || filter === 'home'
            ? api.get<SearchResult[]>(
                `/search${qs({ city: search || cityParam || undefined })}`,
              )
            : Promise.resolve<SearchResult[]>([]),
          api
            .get<NotificationSummary>('/notifications/summary')
            .catch(() => null),
        ]);

        if (myReq !== reqIdRef.current) return;
        setCommunity((prev) => (nextOffset === 0 ? commData : [...prev, ...commData]));
        setKnownNeighborhoods((prev) => {
          const seen = new Map<string, { name: string; city: string }>();
          for (const item of prev) seen.set(`${item.city.toLowerCase()}::${item.name.toLowerCase()}`, item);
          for (const row of commData) {
            const name = row.neighborhood?.trim();
            const rowCity = row.city?.trim();
            if (name && rowCity) {
              seen.set(`${rowCity.toLowerCase()}::${name.toLowerCase()}`, { name, city: rowCity });
            }
          }
          return Array.from(seen.values());
        });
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
    [filter, locationFilter, search],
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

  const detectMyLocation = () => {
    if (Platform.OS !== 'web' || typeof navigator === 'undefined' || !navigator.geolocation) {
      notify('Location', 'Set your city in Profile to automatically scope nearby posts.');
      return;
    }
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        try {
          // Round to ~1.1 km city-level precision before sending to OpenStreetMap Nominatim
          const coarseLat = pos.coords.latitude.toFixed(2);
          const coarseLon = pos.coords.longitude.toFixed(2);
          const res = await fetch(
            `https://nominatim.openstreetmap.org/reverse?format=jsonv2&zoom=12&lat=${encodeURIComponent(coarseLat)}&lon=${encodeURIComponent(coarseLon)}`,
            { headers: { Accept: 'application/json' } },
          );
          if (res.ok) {
            const data = (await res.json()) as {
              address?: {
                city?: string;
                town?: string;
                village?: string;
                municipality?: string;
                county?: string;
              };
            };
            const locality =
              data.address?.city ||
              data.address?.town ||
              data.address?.village ||
              data.address?.municipality ||
              data.address?.county;
            if (locality) {
              setLocationFilter({ mode: 'city', label: locality });
              setShowAreaPicker(false);
              return;
            }
          }
          notify('Location', 'Could not resolve city name — showing Everywhere.');
          setLocationFilter({ mode: 'everywhere', label: 'Everywhere' });
        } catch {
          notify('Location', 'Could not look up your city right now.');
        } finally {
          setLocating(false);
        }
      },
      () => {
        setLocating(false);
        notify('Location permission', 'Allow browser location access or pick a city below.');
      },
      { timeout: 8000 },
    );
  };

  const areaOptions: LocationFilter[] = useMemo(() => {
    const opts: LocationFilter[] = [{ mode: 'everywhere', label: 'Everywhere' }];
    const savedCity = me.city?.trim();
    if (savedCity) {
      opts.push({ mode: 'city', label: savedCity });
    }
    if (locationFilter.mode === 'city' && locationFilter.label !== savedCity) {
      opts.push(locationFilter);
    }
    for (const item of knownNeighborhoods) {
      const isSelected =
        locationFilter.mode === 'neighborhood' &&
        locationFilter.label === item.name &&
        locationFilter.city === item.city;
      if (!isSelected && item.name !== savedCity) {
        opts.push({ mode: 'neighborhood', label: item.name, city: item.city });
      }
    }
    if (locationFilter.mode === 'neighborhood') {
      opts.push(locationFilter);
    }
    return opts;
  }, [me.city, knownNeighborhoods, locationFilter]);

  const locationLabel = locationFilter.label;

  const header = (
    <View style={[styles.container, { maxWidth }]}>
      {!showTopNav && (
        <View style={[styles.mobileHeader, { paddingTop: Math.max(insets.top, 8) + 6 }]}>
          <SwapNestLogo />
          <Row gap={8}>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={`Location: ${locationLabel}`}
              onPress={() => setShowAreaPicker((v) => !v)}
              style={styles.areaPill}>
              <Ionicons name="location-outline" size={14} color={colors.violet} />
              <Txt v="small" color={colors.ink} numberOfLines={1} style={{ maxWidth: 110 }}>
                {locationLabel}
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
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Use my location (coarse city lookup via OpenStreetMap)"
            accessibilityHint="Sends rounded city-level coordinates to OpenStreetMap to detect your city"
            onPress={detectMyLocation}
            disabled={locating}
            style={[styles.filterPill, { borderColor: colors.violet, backgroundColor: colors.violetSoft }]}>
            <Ionicons name="navigate-outline" size={14} color={colors.violet} />
            <Txt v="label" color={colors.violet}>
              {locating ? 'Locating…' : 'Use my location'}
            </Txt>
          </Pressable>
          {areaOptions.map((opt) => {
            const active =
              locationFilter.mode === opt.mode &&
              locationFilter.label === opt.label &&
              (opt.mode !== 'neighborhood' ||
                (locationFilter.mode === 'neighborhood' && locationFilter.city === opt.city));
            const key =
              opt.mode === 'neighborhood' ? `${opt.mode}-${opt.city}-${opt.label}` : `${opt.mode}-${opt.label}`;
            return (
              <Pressable
                key={key}
                onPress={() => {
                  setLocationFilter(opt);
                  setShowAreaPicker(false);
                }}
                style={[styles.filterPill, active && styles.filterPillActive]}>
                <Txt v="label" color={active ? colors.white : colors.ink}>
                  {opt.label}
                </Txt>
              </Pressable>
            );
          })}
        </ScrollView>
      )}

      {/* Warm Peach & Violet Gradient Welcome Banner — compacts cleanly while searching */}
      <LinearGradient
        colors={gradients.heroPeach}
        start={{ x: 0, y: 0 }}
        end={{ x: 1, y: 1 }}
        style={[styles.banner, isSearching && styles.bannerCompact]}>
        <View style={styles.bannerTop}>
          <View style={{ flex: 1, gap: 6 }}>
            {!isSearching && (
              <Row gap={8} style={{ flexWrap: 'wrap' }}>
                <Pressable
                  accessibilityRole="button"
                  onPress={() => router.push('/swaps')}
                  style={(state) => {
                    const hovered = (state as { hovered?: boolean }).hovered;
                    return [
                      styles.quickPill,
                      hovered && { borderColor: colors.violet },
                      state.pressed && { transform: [{ scale: 0.97 }] },
                    ];
                  }}>
                  <Ionicons name="pulse-outline" size={14} color={colors.violet} />
                  <Txt v="small" color={colors.ink}>
                    My Activity
                  </Txt>
                </Pressable>
                <Pressable
                  accessibilityRole="button"
                  onPress={() => router.push('/credits')}
                  style={(state) => {
                    const hovered = (state as { hovered?: boolean }).hovered;
                    return [
                      styles.quickPill,
                      hovered && { borderColor: colors.violet },
                      state.pressed && { transform: [{ scale: 0.97 }] },
                    ];
                  }}>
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
              <Txt v="small" color={colors.ink} style={{ opacity: 0.82 }}>
                Free neighbor help, giveaways, swaps &amp; home stays{' '}
                {locationFilter.mode === 'everywhere' ? 'worldwide.' : `near ${locationLabel}.`}
              </Txt>
            )}
          </View>
          {isDesktop && !isSearching && <NeighborhoodIllustration />}
        </View>
        <SearchBar value={rawSearch} onChangeText={setRawSearch} />
        {!isSearching && (
          <ScrollView
            horizontal
            showsHorizontalScrollIndicator={false}
            contentContainerStyle={{ gap: 8, paddingTop: 2 }}>
            <Row gap={6} style={{ alignItems: 'center' }}>
              <Ionicons name="flame-outline" size={14} color={colors.violet} />
              <Txt v="caption" color={colors.ink} style={{ textTransform: 'none', opacity: 0.75 }}>
                Trending nearby:
              </Txt>
            </Row>
            {TRENDING_SHORTCUTS.map((t) => {
              const active = filter === t.filter;
              return (
                <Pressable
                  key={t.label}
                  accessibilityRole="button"
                  accessibilityState={{ selected: active }}
                  onPress={() => setFilter(active ? 'all' : t.filter)}
                  style={(state) => {
                    const hovered = (state as { hovered?: boolean }).hovered;
                    return [
                      styles.trendingChip,
                      active
                        ? { backgroundColor: colors.violet, borderColor: colors.violet }
                        : { backgroundColor: 'rgba(255,255,255,0.88)', borderColor: hovered ? colors.violet : 'rgba(105,53,223,0.16)' },
                      state.pressed && { transform: [{ scale: 0.96 }] },
                    ];
                  }}>
                  <Ionicons name={t.icon} size={13} color={active ? colors.white : t.tintFg} />
                  <Txt v="small" color={active ? colors.white : colors.ink}>
                    {t.label}
                  </Txt>
                </Pressable>
              );
            })}
          </ScrollView>
        )}
      </LinearGradient>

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
              style={(state) => {
                const hovered = (state as { hovered?: boolean }).hovered;
                return [
                  styles.filterPill,
                  active
                    ? { backgroundColor: colors.violet, borderColor: colors.violet }
                    : catMeta
                      ? { backgroundColor: catMeta.bg, borderColor: hovered ? catMeta.fg : 'transparent' }
                      : hovered
                        ? { borderColor: colors.violet }
                        : undefined,
                  state.pressed && { transform: [{ scale: 0.96 }] },
                ];
              }}>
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
              accessibilityLabel={`Location: ${locationLabel}`}
              onPress={() => setShowAreaPicker((v) => !v)}
              style={styles.areaPill}>
              <Ionicons name="location-outline" size={14} color={colors.violet} />
              <Txt v="small" color={colors.ink} numberOfLines={1}>
                {locationLabel}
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

  const shareListing = async (c: CommunityListing) => {
    const shareText = `${c.title} — ${c.neighborhood || c.city} on SwapNest`;
    const shareUrl =
      Platform.OS === 'web' && typeof window !== 'undefined' && window.location?.origin
        ? `${window.location.origin}/community/${c.id}`
        : '';
    try {
      if (Platform.OS === 'web') {
        if (typeof navigator !== 'undefined' && typeof navigator.share === 'function') {
          await navigator.share({ title: c.title, text: shareText, url: shareUrl || undefined });
          return;
        }
        if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
          await navigator.clipboard.writeText(shareUrl ? `${shareText}\n${shareUrl}` : shareText);
          notify('Link copied', 'Post link copied to your clipboard.');
          return;
        }
        notify('Share link', shareUrl || shareText);
        return;
      }
      await Share.share({ title: c.title, message: shareText });
    } catch (err) {
      if (err instanceof Error && err.name === 'AbortError') return;
      notify('Share link', shareUrl || shareText);
    }
  };

  const renderItem = ({ item }: { item: FeedCardItem }) => {
    if (item.kind === 'community') {
      const c = item.data;
      const catKey = c.listing_type as CategoryKey;
      return (
        <View style={[styles.gridCell, { flex: 1 / columns }]}>
          <View style={styles.postCard}>
            <View style={styles.thumbWrap}>
              <Pressable
                accessibilityRole="link"
                accessibilityLabel={`Open ${c.title}`}
                onPress={() => router.push(`/community/${c.id}`)}
                style={(state) => {
                  const hovered = (state as { hovered?: boolean }).hovered;
                  return [
                    hovered && { opacity: 0.96 },
                    state.pressed && { opacity: 0.9 },
                  ];
                }}>
                {c.photos?.[0] ? (
                  <Image
                    source={{ uri: c.photos[0].startsWith('/') ? `${API_URL}${c.photos[0]}` : c.photos[0] }}
                    style={styles.cardThumb}
                    contentFit="cover"
                    cachePolicy="memory-disk"
                    transition={200}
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
                <View style={styles.photoPricePill}>
                  <Txt v="caption" color={colors.ink} style={{ textTransform: 'none' }}>
                    Free · 0 credits
                  </Txt>
                </View>
              </Pressable>
              <View style={styles.photoActions}>
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel={`Share ${c.title}`}
                  hitSlop={6}
                  onPress={() => void shareListing(c)}
                  style={({ pressed }) => [styles.photoActionBtn, pressed && { transform: [{ scale: 0.9 }] }]}>
                  <Ionicons name="share-outline" size={15} color={colors.ink} />
                </Pressable>
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel={c.saved_by_me ? 'Remove bookmark' : 'Save post'}
                  hitSlop={6}
                  onPress={() => void toggleSave(c)}
                  style={({ pressed }) => [styles.photoActionBtn, pressed && { transform: [{ scale: 0.9 }] }]}>
                  <Ionicons
                    name={c.saved_by_me ? 'bookmark' : 'bookmark-outline'}
                    size={16}
                    color={c.saved_by_me ? colors.violet : colors.ink}
                  />
                </Pressable>
              </View>
            </View>
            <View style={styles.cardBody}>
              <CategoryBadge category={catKey} compact />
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
              <Row gap={6} style={{ paddingTop: 2 }}>
                <Avatar uri={c.owner.avatar_url} size={22} />
                <Txt v="caption" color={colors.ink} numberOfLines={1} style={{ textTransform: 'none', flexShrink: 1 }}>
                  {c.owner.name}
                </Txt>
                <VerifiedPill verified={c.owner.verified} compact />
              </Row>
              <View style={styles.cardMeta}>
                <Txt v="caption" color={colors.muted} numberOfLines={1} style={{ textTransform: 'none', flex: 1 }}>
                  {c.neighborhood || c.city}
                </Txt>
                <Pressable
                  accessibilityRole="button"
                  accessibilityLabel={c.liked_by_me ? 'Unlike' : 'Like'}
                  hitSlop={8}
                  onPress={() => void toggleLike(c)}
                  style={({ pressed }) => [styles.likeBtn, pressed && { transform: [{ scale: 0.92 }] }]}>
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
          style={(state) => {
            const hovered = (state as { hovered?: boolean }).hovered;
            return [
              styles.postCard,
              hovered && { borderColor: '#D6C5FA' },
              state.pressed && { opacity: 0.94, transform: [{ scale: 0.985 }] },
            ];
          }}>
          <View style={styles.thumbWrap}>
            <Image
              source={r.home.photo ? { uri: r.home.photo } : undefined}
              style={styles.cardThumb}
              contentFit="cover"
              cachePolicy="memory-disk"
              transition={200}
            />
            <View style={styles.photoPricePill}>
              <Txt v="caption" color={colors.violet} style={{ textTransform: 'none' }}>
                {r.total_credits} credits
              </Txt>
            </View>
          </View>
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
                {r.home.bedrooms} bd · Sleeps {r.home.sleeps}
              </Txt>
              <Txt v="caption" color={colors.muted} style={{ textTransform: 'none' }}>
                Home exchange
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
            <View style={[styles.container, { maxWidth }]}>
              <SkeletonGrid columns={columns} count={columns * 2} />
            </View>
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
    backgroundColor: 'rgba(255,255,255,0.88)',
    borderWidth: 1,
    borderColor: 'rgba(105,53,223,0.14)',
    paddingHorizontal: 11,
    paddingVertical: 5,
    borderRadius: radius.pill,
  },
  trendingChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    paddingHorizontal: 11,
    paddingVertical: 6,
    borderRadius: radius.pill,
    borderWidth: 1,
  },
  thumbWrap: { position: 'relative' },
  photoPricePill: {
    position: 'absolute',
    bottom: 8,
    left: 8,
    backgroundColor: 'rgba(255,255,255,0.94)',
    paddingHorizontal: 9,
    paddingVertical: 3,
    borderRadius: radius.pill,
    borderWidth: 1,
    borderColor: 'rgba(38,32,60,0.08)',
  },
  photoActions: {
    position: 'absolute',
    top: 8,
    right: 8,
    flexDirection: 'row',
    gap: 6,
  },
  photoActionBtn: {
    width: 30,
    height: 30,
    borderRadius: 15,
    backgroundColor: 'rgba(255,255,255,0.92)',
    alignItems: 'center',
    justifyContent: 'center',
    shadowColor: '#26203C',
    shadowOpacity: 0.14,
    shadowRadius: 6,
    shadowOffset: { width: 0, height: 2 },
    elevation: 2,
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
    alignSelf: 'stretch',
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
