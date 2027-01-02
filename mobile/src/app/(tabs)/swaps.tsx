import Ionicons from '@expo/vector-icons/Ionicons';
import { Image } from 'expo-image';
import { router } from 'expo-router';
import { useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import { StatusPill } from '@/components/StatusPill';
import { Avatar, Button, Card, Empty, ErrorNote, Field, Loading, Row, Screen, Section, Txt } from '@/components/ui';
import { useLoad } from '@/hooks/useLoad';
import { api } from '@/lib/api';
import { fmtRange, plural } from '@/lib/format';
import { colors, radius } from '@/lib/theme';
import type { PresencePrefs, ReciprocalMatch, Swap } from '@/lib/types';

export default function Swaps() {
  const [tab, setTab] = useState<'guest' | 'host' | 'matches'>('guest');
  const { data, error, refreshing, reload } = useLoad(() => api.get<Swap[]>('/swaps'));
  const reciprocal = useLoad(() => api.get<ReciprocalMatch[]>('/swaps/reciprocal-matches'));
  const prefs = useLoad(() => api.get<PresencePrefs>('/presence/preferences'));

  const [destDraft, setDestDraft] = useState<string | null>(null);
  const [savingDest, setSavingDest] = useState(false);

  const destInput = destDraft ?? (prefs.data?.preferred_destinations.join(', ') ?? '');

  async function saveDestinations() {
    setSavingDest(true);
    try {
      const items = destInput
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean);
      await api.put('/presence/preferences', { preferred_destinations: items });
      setDestDraft(null);
      await Promise.all([prefs.reload(), reciprocal.reload()]);
    } finally {
      setSavingDest(false);
    }
  }

  const list = (data ?? []).filter((s) => s.role === tab);
  const needsYou = (data ?? []).filter((s) => s.role === 'host' && s.status === 'pending').length;
  const matchCount = reciprocal.data?.length ?? 0;

  return (
    <Screen
      refreshing={refreshing || reciprocal.refreshing}
      onRefresh={() => {
        void reload(true);
        void reciprocal.reload(true);
      }}>
      <View style={{ gap: 4, paddingTop: 12 }}>
        <Txt v="h1">Home Swaps</Txt>
        <Txt color={colors.muted}>Worldwide exchanges, reciprocal matches, agreements &amp; credits.</Txt>
      </View>
      <View style={styles.segment}>
        {(
          [
            ['guest', 'My trips'],
            ['host', `Hosting${needsYou ? ` · ${needsYou}` : ''}`],
            ['matches', `Matches${matchCount ? ` (${matchCount})` : ''}`],
          ] as const
        ).map(([key, label]) => (
          <Pressable
            key={key}
            onPress={() => setTab(key)}
            style={[styles.segBtn, tab === key && styles.segOn]}
            accessibilityRole="tab"
            accessibilityState={{ selected: tab === key }}>
            <Txt v="label" color={tab === key ? colors.white : colors.muted} numberOfLines={1}>
              {label}
            </Txt>
          </Pressable>
        ))}
      </View>

      <ErrorNote text={error || reciprocal.error} />

      {tab === 'matches' ? (
        <>
          <Card style={{ gap: 10 }}>
            <Txt v="h3">Preferred Swap Destinations</Txt>
            <Txt v="small" color={colors.muted}>
              Add cities you’d love to visit (or type “Worldwide” / “Anywhere”) for automatic mutual 1-to-1 matching.
            </Txt>
            <Field
              label="Destinations (comma-separated)"
              value={destInput}
              onChangeText={setDestDraft}
              placeholder="Orlando, FL, Asheville, NC, London, Worldwide"
            />
            <Button small title="Save & Find Matches" loading={savingDest} onPress={() => void saveDestinations()} />
          </Card>

          <Section title="Automatic reciprocal matches">
            {(reciprocal.data ?? []).length === 0 ? (
              <Empty
                icon="sparkles-outline"
                title="No mutual matches yet"
                body="Add your preferred destinations above and ensure your home has an open availability window."
              />
            ) : (
              (reciprocal.data ?? []).map((m, idx) => (
                <Card
                  key={`${m.my_home.id}-${m.their_home.id}-${idx}`}
                  onPress={() => router.push({ pathname: '/home/[id]', params: { id: m.their_home.id } })}
                  style={{ gap: 10 }}>
                  <Row style={{ justifyContent: 'space-between' }}>
                    <View style={styles.matchPill}>
                      <Ionicons name="sparkles" size={12} color={colors.emerald} />
                      <Txt v="caption" color={colors.emerald}>{m.reason}</Txt>
                    </View>
                    <Txt v="caption" color={colors.muted}>{m.their_home.credits_per_night} cr/night</Txt>
                  </Row>
                  <Row gap={12}>
                    <Image source={m.their_home.photo ? { uri: m.their_home.photo } : undefined} style={styles.thumb} contentFit="cover" />
                    <View style={{ flex: 1, gap: 4 }}>
                      <Txt v="h3" numberOfLines={1}>{m.their_home.title}</Txt>
                      <Txt v="small" color={colors.muted}>
                        {m.their_home.city}, {m.their_home.state} · {m.their_home.bedrooms} BR · Sleeps {m.their_home.sleeps}
                      </Txt>
                      <Txt v="caption" color={colors.violet}>
                        Open: {fmtRange(m.their_available_window.start, m.their_available_window.end)}
                      </Txt>
                    </View>
                  </Row>
                </Card>
              ))
            )}
          </Section>
        </>
      ) : !data && !error ? (
        <Loading />
      ) : list.length === 0 ? (
        <Empty
          icon={tab === 'guest' ? 'airplane-outline' : 'home-outline'}
          title={tab === 'guest' ? 'No trips yet' : 'No one has asked yet'}
          body={tab === 'guest' ? 'Find a home on Explore and send a request.' : 'Add away windows to your home so members can find it.'}
        />
      ) : (
        list.map((s) => <SwapRow key={s.id} swap={s} />)
      )}
    </Screen>
  );
}

function SwapRow({ swap }: { swap: Swap }) {
  const other = swap.role === 'guest' ? swap.host : swap.guest;
  const action =
    swap.status === 'pending' && swap.role === 'host'
      ? 'Reply to request'
      : swap.status === 'accepted' && !(swap.role === 'guest' ? swap.guest_signed : swap.host_signed)
        ? 'Sign the agreement'
        : swap.status === 'accepted' && swap.role === 'host' && swap.checkout_done
          ? 'Release credits'
          : swap.status === 'completed' && !swap.reviewed
            ? 'Leave a review'
            : null;
  return (
    <Card onPress={() => router.push({ pathname: '/swap/[id]', params: { id: swap.id } })} style={{ padding: 12, gap: 12 }}>
      <Row gap={12}>
        <Image source={swap.home.photo ? { uri: swap.home.photo } : undefined} style={styles.thumb} contentFit="cover" />
        <View style={{ flex: 1, gap: 4 }}>
          <Row style={{ justifyContent: 'space-between' }}>
            <Txt v="caption" color={colors.muted}>
              {swap.home.city}
              {swap.chain_id ? ' · chain' : ''}
            </Txt>
            <StatusPill status={swap.status} live={swap.status === 'accepted' && swap.checkin_done && !swap.checkout_done} />
          </Row>
          <Txt v="h3" numberOfLines={1}>
            {swap.home.title}
          </Txt>
          <Txt v="small" color={colors.muted}>
            {fmtRange(swap.start, swap.end)} · {plural(swap.nights, 'night')} · {swap.credits} cr
          </Txt>
          <Row gap={6}>
            <Avatar uri={other.avatar_url} size={20} />
            <Txt v="small">
              {swap.role === 'guest' ? 'Host' : 'Guest'}: {other.name}
            </Txt>
          </Row>
        </View>
      </Row>
      {action && (
        <Row style={styles.action}>
          <Txt v="label" color={colors.orange}>
            {action}
          </Txt>
          <Ionicons name="arrow-forward" size={16} color={colors.orange} />
        </Row>
      )}
    </Card>
  );
}

const styles = StyleSheet.create({
  segment: { flexDirection: 'row', backgroundColor: colors.surface, borderRadius: 999, padding: 4, borderWidth: 1, borderColor: colors.line },
  segBtn: { flex: 1, alignItems: 'center', paddingVertical: 10, borderRadius: 999 },
  segOn: { backgroundColor: colors.violet },
  thumb: { width: 92, height: 92, borderRadius: radius.md, backgroundColor: colors.violetSoft },
  action: { justifyContent: 'space-between', backgroundColor: colors.orangeSoft, paddingHorizontal: 14, paddingVertical: 10, borderRadius: radius.md },
  matchPill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: radius.pill,
    backgroundColor: '#ECFDF5',
  },
});
