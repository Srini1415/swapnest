import Ionicons from '@expo/vector-icons/Ionicons';
import { Image } from 'expo-image';
import { router } from 'expo-router';
import { useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import { StatusPill } from '@/components/StatusPill';
import { Avatar, Card, Empty, ErrorNote, Loading, Row, Screen, Txt } from '@/components/ui';
import { useLoad } from '@/hooks/useLoad';
import { api } from '@/lib/api';
import { fmtRange, plural } from '@/lib/format';
import { colors, radius } from '@/lib/theme';
import type { Swap } from '@/lib/types';

export default function Swaps() {
  const [tab, setTab] = useState<'guest' | 'host'>('guest');
  const { data, error, refreshing, reload } = useLoad(() => api.get<Swap[]>('/swaps'));
  const list = (data ?? []).filter((s) => s.role === tab);
  const needsYou = (data ?? []).filter((s) => s.role === 'host' && s.status === 'pending').length;

  return (
    <Screen refreshing={refreshing} onRefresh={() => reload(true)}>
      <View style={{ gap: 4, paddingTop: 12 }}>
        <Txt v="h1">Your swaps</Txt>
        <Txt color={colors.muted}>Requests, agreements and messages in one place.</Txt>
      </View>
      <View style={styles.segment}>
        {(
          [
            ['guest', 'My trips'],
            ['host', 'Hosting'],
          ] as const
        ).map(([key, label]) => (
          <Pressable key={key} onPress={() => setTab(key)} style={[styles.segBtn, tab === key && styles.segOn]} accessibilityRole="tab">
            <Txt v="label" color={tab === key ? colors.white : colors.muted}>
              {label}
              {key === 'host' && needsYou ? ` · ${needsYou} new` : ''}
            </Txt>
          </Pressable>
        ))}
      </View>
      <ErrorNote text={error} />
      {!data && !error ? (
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
  segment: { flexDirection: 'row', backgroundColor: '#EFEAE2', borderRadius: 999, padding: 4 },
  segBtn: { flex: 1, alignItems: 'center', paddingVertical: 10, borderRadius: 999 },
  segOn: { backgroundColor: colors.teal },
  thumb: { width: 92, height: 92, borderRadius: radius.md, backgroundColor: colors.tealSoft },
  action: { justifyContent: 'space-between', backgroundColor: colors.orangeSoft, paddingHorizontal: 14, paddingVertical: 10, borderRadius: radius.md },
});
