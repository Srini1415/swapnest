import Ionicons from '@expo/vector-icons/Ionicons';
import { router, useFocusEffect } from 'expo-router';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, View } from 'react-native';

import { CategoryBadge, SearchBar } from '@/components/Brand';
import { StatusPill } from '@/components/StatusPill';
import { Avatar, Button, Card, Empty, ErrorNote, Loading, Row, Screen, Section, Txt } from '@/components/ui';
import { useLoad } from '@/hooks/useLoad';
import { api } from '@/lib/api';
import { useMe } from '@/lib/auth';
import { fmtRange } from '@/lib/format';
import { realtime } from '@/lib/realtime';
import { colors, radius, type CategoryKey } from '@/lib/theme';
import type { CallSession, CommunityOffer, DirectConversation, ScheduledCall, Swap } from '@/lib/types';

type MsgTab = 'direct' | 'requests' | 'calls' | 'activity';

function formatLocalDateTime(isoUtc: string): string {
  try {
    const dt = new Date(isoUtc);
    return new Intl.DateTimeFormat(undefined, {
      dateStyle: 'medium',
      timeStyle: 'short',
      timeZoneName: 'short',
    }).format(dt);
  } catch {
    return isoUtc;
  }
}

export default function MessagesTab() {
  const me = useMe();
  const [tab, setTab] = useState<MsgTab>('direct');
  const [search, setSearch] = useState('');
  const [busyId, setBusyId] = useState<string | null>(null);

  const dms = useLoad(() => api.get<DirectConversation[]>('/dm/conversations'));
  const calls = useLoad(() => api.get<CallSession[]>('/calls/sessions'));
  const scheduled = useLoad(() => api.get<ScheduledCall[]>('/calls/scheduled'));
  const swaps = useLoad(() => api.get<Swap[]>('/swaps'));
  const offers = useLoad(() => api.get<CommunityOffer[]>('/community/my-offers'));

  const { reload: reloadDms } = dms;
  const { reload: reloadCalls } = calls;
  const { reload: reloadScheduled } = scheduled;
  const { reload: reloadSwaps } = swaps;
  const { reload: reloadOffers } = offers;

  const reloadAll = useCallback(
    (refresh = false) => {
      void reloadDms(refresh);
      void reloadCalls(refresh);
      void reloadScheduled(refresh);
      void reloadSwaps(refresh);
      void reloadOffers(refresh);
    },
    [reloadDms, reloadCalls, reloadScheduled, reloadSwaps, reloadOffers],
  );

  useFocusEffect(
    useCallback(() => {
      reloadAll(false);
    }, [reloadAll]),
  );

  useEffect(() => {
    return realtime.subscribe((evt) => {
      if (
        evt.type === 'chat:message' ||
        evt.type === 'chat:request' ||
        evt.type === 'chat:accepted' ||
        evt.type === 'call:incoming' ||
        evt.type === 'call:scheduled' ||
        evt.type === 'call:scheduled_update'
      ) {
        reloadAll(false);
      }
    });
  }, [reloadAll]);

  const q = search.trim().toLowerCase();
  const allDms = useMemo(() => dms.data ?? [], [dms.data]);
  const acceptedDms = useMemo(
    () =>
      allDms.filter(
        (c) =>
          c.status === 'accepted' &&
          !c.archived &&
          (!q ||
            c.other.name.toLowerCase().includes(q) ||
            (c.last_message?.body.toLowerCase().includes(q) ?? false)),
      ),
    [allDms, q],
  );
  const requestDms = useMemo(
    () =>
      allDms.filter(
        (c) =>
          c.status === 'pending' &&
          (!q || c.other.name.toLowerCase().includes(q)),
      ),
    [allDms, q],
  );

  async function respondRequest(cid: string, action: 'accept' | 'decline') {
    setBusyId(cid);
    try {
      await api.post(`/dm/conversations/${cid}/respond`, { action });
      reloadAll(false);
    } finally {
      setBusyId(null);
    }
  }

  async function respondScheduled(sid: string, action: 'accept' | 'decline' | 'cancel') {
    setBusyId(sid);
    try {
      await api.post(`/calls/scheduled/${sid}/respond`, { action });
      reloadAll(false);
    } finally {
      setBusyId(null);
    }
  }

  const loading = !dms.data && !dms.error;
  const anyError = dms.error || calls.error || scheduled.error || swaps.error || offers.error;

  return (
    <Screen
      refreshing={dms.refreshing || swaps.refreshing}
      onRefresh={() => reloadAll(true)}>
      <Row style={{ justifyContent: 'space-between', paddingTop: 8 }}>
        <View style={{ flex: 1 }}>
          <Txt v="h1">Messages & Calls</Txt>
          <Txt color={colors.muted}>Real-time private chat, voice/video calling & scheduled calls.</Txt>
        </View>
      </Row>

      <SearchBar value={search} onChangeText={setSearch} placeholder="Search conversations or messages..." />

      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginHorizontal: -4 }}>
        <Row gap={8} style={{ paddingHorizontal: 4 }}>
          {(
            [
              ['direct', `Chats (${acceptedDms.length})`],
              ['requests', `Requests${requestDms.length ? ` (${requestDms.length})` : ''}`],
              ['calls', `Calls (${(calls.data?.length ?? 0) + (scheduled.data?.length ?? 0)})`],
              ['activity', `Swaps & Offers (${(swaps.data?.length ?? 0) + (offers.data?.length ?? 0)})`],
            ] as [MsgTab, string][]
          ).map(([key, label]) => {
            const active = tab === key;
            return (
              <Pressable
                key={key}
                onPress={() => setTab(key)}
                style={[styles.segPill, active && styles.segPillActive]}
                accessibilityRole="tab"
                accessibilityState={{ selected: active }}>
                <Txt v="label" color={active ? colors.white : colors.muted}>
                  {label}
                </Txt>
              </Pressable>
            );
          })}
        </Row>
      </ScrollView>

      <ErrorNote text={anyError} />

      {loading ? (
        <Loading />
      ) : tab === 'direct' ? (
        acceptedDms.length === 0 ? (
          <Empty
            icon="chatbubble-ellipses-outline"
            title="No direct chats yet"
            body="Open any neighbor's post on Explore and tap Message to start a private real-time conversation.">
            <Button title="Explore nearby" onPress={() => router.push('/')} />
          </Empty>
        ) : (
          <Section title="Real-time direct chats">
            {acceptedDms.map((c) => (
              <Card key={c.id} onPress={() => router.push({ pathname: '/dm/[id]', params: { id: c.id } })} style={{ gap: 8 }}>
                <Row gap={12}>
                  <View>
                    <Avatar uri={c.other.avatar_url} size={46} />
                    {c.other.online && <View style={styles.onlineDot} />}
                  </View>
                  <View style={{ flex: 1, gap: 2 }}>
                    <Row style={{ justifyContent: 'space-between' }}>
                      <Row gap={6}>
                        <Txt v="h3">{c.other.name}</Txt>
                        {c.other.verified && <Ionicons name="checkmark-circle" size={14} color={colors.emerald} />}
                      </Row>
                      {c.unread_count > 0 && (
                        <View style={styles.unreadPill}>
                          <Txt v="caption" color={colors.white} style={{ fontSize: 11 }}>
                            {c.unread_count}
                          </Txt>
                        </View>
                      )}
                    </Row>
                    <Txt v="small" color={colors.muted} numberOfLines={1}>
                      {c.last_message ? c.last_message.body : `Connected · ${c.other.city || 'Worldwide'}`}
                    </Txt>
                  </View>
                  <Ionicons name="chevron-forward" size={18} color={colors.faint} />
                </Row>
              </Card>
            ))}
          </Section>
        )
      ) : tab === 'requests' ? (
        requestDms.length === 0 ? (
          <Empty
            icon="person-add-outline"
            title="No pending contact requests"
            body="Contact requests must be accepted before members can exchange direct messages or place voice/video calls."
          />
        ) : (
          <Section title="Contact requests">
            {requestDms.map((c) => (
              <Card key={c.id} style={{ gap: 10 }}>
                <Row gap={12}>
                  <Avatar uri={c.other.avatar_url} size={44} />
                  <View style={{ flex: 1 }}>
                    <Txt v="h3">{c.other.name}</Txt>
                    <Txt v="small" color={colors.muted}>
                      {c.i_requested ? 'Awaiting their approval before messaging or calling' : 'Wants to connect with you privately'}
                    </Txt>
                  </View>
                </Row>
                {!c.i_requested && (
                  <Row gap={8}>
                    <Button
                      small
                      title="Accept"
                      loading={busyId === c.id}
                      onPress={() => void respondRequest(c.id, 'accept')}
                      style={{ flex: 1 }}
                    />
                    <Button
                      small
                      variant="outline"
                      title="Decline"
                      disabled={busyId === c.id}
                      onPress={() => void respondRequest(c.id, 'decline')}
                      style={{ flex: 1 }}
                    />
                  </Row>
                )}
              </Card>
            ))}
          </Section>
        )
      ) : tab === 'calls' ? (
        <>
          <Section title="Scheduled voice & video calls (auto-converted to your timezone)">
            {(scheduled.data ?? []).length === 0 ? (
              <Card>
                <Txt color={colors.muted}>No scheduled calls yet. Open any accepted direct chat to schedule a call.</Txt>
              </Card>
            ) : (
              (scheduled.data ?? []).map((sc) => {
                const isInvitee = sc.invitee_id === me.id;
                return (
                  <Card key={sc.id} style={{ gap: 8 }}>
                    <Row style={{ justifyContent: 'space-between' }}>
                      <Row gap={6}>
                        <Ionicons name={sc.call_type === 'video' ? 'videocam' : 'call'} size={16} color={colors.violet} />
                        <Txt v="h3">{sc.call_type === 'video' ? 'Video Call' : 'Voice Call'}</Txt>
                      </Row>
                      <Txt v="caption" color={sc.status === 'accepted' ? colors.emerald : colors.violet}>
                        {sc.status}
                      </Txt>
                    </Row>
                    <Txt v="small">{formatLocalDateTime(sc.scheduled_for_utc)}</Txt>
                    {!!sc.note && <Txt v="small" color={colors.muted}>{sc.note}</Txt>}
                    {sc.status === 'proposed' && isInvitee && (
                      <Row gap={8}>
                        <Button small title="Accept" loading={busyId === sc.id} onPress={() => void respondScheduled(sc.id, 'accept')} style={{ flex: 1 }} />
                        <Button small variant="outline" title="Decline" onPress={() => void respondScheduled(sc.id, 'decline')} style={{ flex: 1 }} />
                      </Row>
                    )}
                    {sc.status === 'proposed' && !isInvitee && (
                      <Button small variant="outline" title="Cancel" onPress={() => void respondScheduled(sc.id, 'cancel')} />
                    )}
                  </Card>
                );
              })
            )}
          </Section>

          <Section title="Recent call history">
            {(calls.data ?? []).length === 0 ? (
              <Card>
                <Txt color={colors.muted}>No voice or video calls yet.</Txt>
              </Card>
            ) : (
              (calls.data ?? []).map((cs) => (
                <Card key={cs.id} onPress={() => router.push({ pathname: '/dm/[id]', params: { id: cs.conversation_id } })}>
                  <Row style={{ justifyContent: 'space-between' }}>
                    <Row gap={10}>
                      <Ionicons
                        name={cs.call_type === 'video' ? 'videocam-outline' : 'call-outline'}
                        size={18}
                        color={cs.status === 'missed' ? colors.danger : colors.violet}
                      />
                      <View>
                        <Txt v="label">
                          {cs.caller_id === me.id ? 'Outgoing' : 'Incoming'} {cs.call_type} call
                        </Txt>
                        <Txt v="caption" color={colors.muted}>
                          {cs.status} {cs.duration_sec > 0 ? `· ${cs.duration_sec}s` : ''} · {formatLocalDateTime(cs.started_at)}
                        </Txt>
                      </View>
                    </Row>
                    <Ionicons name="chevron-forward" size={16} color={colors.faint} />
                  </Row>
                </Card>
              ))
            )}
          </Section>
        </>
      ) : (
        <>
          {(offers.data ?? []).length > 0 && (
            <Section title="Community offer chats">
              {(offers.data ?? []).map((o) => (
                <Card key={o.id} onPress={() => router.push(`/community/${o.listing_id}`)} style={{ gap: 8 }}>
                  <Row style={{ justifyContent: 'space-between' }}>
                    <CategoryBadge category={(o.listing_type as CategoryKey) || 'help_request'} compact />
                    <Txt v="caption" color={colors.violet}>{o.status}</Txt>
                  </Row>
                  <Txt v="h3">{o.listing_title}</Txt>
                  <Txt v="small" color={colors.muted} numberOfLines={2}>
                    {o.requester.name}: “{o.message}”
                  </Txt>
                </Card>
              ))}
            </Section>
          )}
          {(swaps.data ?? []).length > 0 && (
            <Section title="Home exchange chats">
              {(swaps.data ?? []).map((s) => {
                const other = s.role === 'guest' ? s.host : s.guest;
                return (
                  <Card key={s.id} onPress={() => router.push(`/swap/${s.id}`)} style={{ gap: 8 }}>
                    <Row gap={12}>
                      <Avatar uri={other.avatar_url} size={42} />
                      <View style={{ flex: 1 }}>
                        <Txt v="h3">{other.name}</Txt>
                        <Txt v="small" color={colors.muted} numberOfLines={1}>
                          {s.home.title} · {fmtRange(s.start, s.end)}
                        </Txt>
                      </View>
                      <StatusPill status={s.status} />
                      <Ionicons name="chevron-forward" size={18} color={colors.faint} />
                    </Row>
                  </Card>
                );
              })}
            </Section>
          )}
          {(offers.data ?? []).length === 0 && (swaps.data ?? []).length === 0 && (
            <Empty icon="swap-horizontal-outline" title="No swap or offer chats yet" body="Home exchange and community offer conversations appear here." />
          )}
        </>
      )}
    </Screen>
  );
}

const styles = StyleSheet.create({
  segPill: {
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderRadius: radius.pill,
    backgroundColor: colors.surface,
    borderWidth: 1,
    borderColor: colors.line,
  },
  segPillActive: {
    backgroundColor: colors.violet,
    borderColor: colors.violet,
  },
  onlineDot: {
    position: 'absolute',
    right: 0,
    bottom: 0,
    width: 12,
    height: 12,
    borderRadius: 6,
    backgroundColor: colors.emerald,
    borderWidth: 2,
    borderColor: colors.white,
  },
  unreadPill: {
    minWidth: 20,
    height: 20,
    borderRadius: 10,
    backgroundColor: colors.violet,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 6,
  },
});
