import Ionicons from '@expo/vector-icons/Ionicons';
import { Image } from 'expo-image';
import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, TextInput, View, Pressable } from 'react-native';

import { RulesList } from '@/components/RulesList';
import { Sheet } from '@/components/Sheet';
import { StatusPill } from '@/components/StatusPill';
import { Avatar, Button, Card, Chip, Divider, ErrorNote, Field, IconCircle, Loading, Row, Screen, Stars, Txt } from '@/components/ui';
import { useLoad } from '@/hooks/useLoad';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { daysBetween, fmtRange, parseDate, plural, today } from '@/lib/format';
import { confirm, errorText, notify } from '@/lib/notify';
import { colors, fonts, radius } from '@/lib/theme';
import type { Message, Swap } from '@/lib/types';

const REPORT_KINDS = [
  ['damage', 'Damage'],
  ['cleanliness', 'Cleanliness'],
  ['safety', 'Safety'],
  ['no_show', 'No-show'],
  ['other', 'Other'],
] as const;

function guestRefund(swap: Swap): number {
  const days = daysBetween(today(), parseDate(swap.start));
  if (days >= 14) return swap.credits;
  if (days >= 7) return Math.floor(swap.credits / 2);
  return 0;
}

export default function SwapDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { user, refresh } = useAuth();
  const swapQ = useLoad(() => api.get<Swap>(`/swaps/${id}`), [id]);
  const msgQ = useLoad(() => api.get<Message[]>(`/swaps/${id}/messages`), [id]);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [draft, setDraft] = useState('');
  const [reportOpen, setReportOpen] = useState(false);
  const [reviewOpen, setReviewOpen] = useState(false);

  const swap = swapQ.data;
  if (swapQ.error) return <Screen><ErrorNote text={swapQ.error} /></Screen>;
  if (!swap || !user) return <Loading />;

  const isGuest = swap.role === 'guest';
  const other = isGuest ? swap.host : swap.guest;
  const iSigned = isGuest ? swap.guest_signed : swap.host_signed;
  const theySigned = isGuest ? swap.host_signed : swap.guest_signed;
  const live = swap.status === 'accepted' && swap.checkin_done && !swap.checkout_done;

  const act = async (action: string, label: string) => {
    setBusy(action);
    setError(null);
    try {
      swapQ.setData(await api.post<Swap>(`/swaps/${swap.id}/${action}`));
      await swapQ.reload();
      await refresh();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(null);
    }
    return label;
  };

  const cancel = async () => {
    let msg = 'This withdraws your request. No credits have been taken yet.';
    if (swap.status === 'accepted') {
      msg = isGuest
        ? `Under the cancellation policy you get ${guestRefund(swap)} of ${swap.credits} credits back.`
        : `${swap.guest.name} gets a full refund and you pay a 25-credit host cancellation fee.`;
    }
    if (await confirm('Cancel this swap?', msg, 'Cancel swap')) await act('cancel', 'Cancelled');
  };

  const sendMessage = async () => {
    const body = draft.trim();
    if (!body) return;
    setDraft('');
    try {
      const m = await api.post<Message>(`/swaps/${swap.id}/messages`, { body });
      msgQ.setData([...(msgQ.data ?? []), m]);
    } catch (e) {
      notify('Message not sent', errorText(e));
      setDraft(body);
    }
  };

  const steps = [
    { label: 'Requested', done: true },
    { label: 'Accepted', done: ['accepted', 'completed'].includes(swap.status) },
    { label: 'Signed', done: swap.guest_signed && swap.host_signed },
    { label: 'Checked in', done: swap.checkin_done },
    { label: 'Checked out', done: swap.checkout_done },
    { label: 'Credits released', done: swap.status === 'completed' },
  ];
  const ended = swap.status === 'declined' || swap.status === 'cancelled';

  return (
    <Screen>
      <Row style={{ justifyContent: 'space-between', paddingTop: 8 }}>
        <IconCircle name="chevron-back" onPress={() => (router.canGoBack() ? router.back() : router.replace('/swaps'))} />
        <StatusPill status={swap.status} live={live} />
      </Row>

      <Card onPress={() => router.push({ pathname: '/home/[id]', params: { id: swap.home.id } })} style={{ padding: 0, overflow: 'hidden' }}>
        <Image source={swap.home.photo ? { uri: swap.home.photo } : undefined} style={{ height: 160, backgroundColor: colors.tealSoft }} contentFit="cover" />
        <View style={{ padding: 16, gap: 4 }}>
          <Txt v="caption" color={colors.muted}>
            {isGuest ? 'Your stay' : 'Staying at your home'} · swap #{swap.id}
          </Txt>
          <Txt v="h2">{swap.home.title}</Txt>
          <Txt color={colors.muted}>
            {fmtRange(swap.start, swap.end)} · {plural(swap.nights, 'night')} · {swap.credits} credits
          </Txt>
        </View>
      </Card>

      <Card onPress={() => router.push({ pathname: '/user/[id]', params: { id: other.id } })}>
        <Row gap={12}>
          <Avatar uri={other.avatar_url} size={46} />
          <View style={{ flex: 1 }}>
            <Txt v="caption" color={colors.muted}>
              {isGuest ? 'Your host' : 'Your guest'}
            </Txt>
            <Row gap={6}>
              <Txt v="h3">{other.name}</Txt>
              {other.verified && <Ionicons name="checkmark-circle" size={16} color={colors.teal} />}
            </Row>
          </View>
          <Ionicons name="chevron-forward" size={18} color={colors.faint} />
        </Row>
        {!!swap.note && (
          <View style={styles.note}>
            <Txt v="small" color={colors.muted}>
              {swap.guest.name.split(' ')[0]} wrote: “{swap.note}”
            </Txt>
          </View>
        )}
      </Card>

      {swap.chain && swap.chain.length > 1 && (
        <Card style={{ gap: 10 }}>
          <Row gap={8}>
            <Ionicons name="git-network" size={18} color={colors.orange} />
            <Txt v="h3">Part of a {swap.chain.length}-way swap chain</Txt>
          </Row>
          {swap.chain.map((c) => (
            <Row key={c.id} style={{ justifyContent: 'space-between', alignItems: 'flex-start' }}>
              <View style={{ flex: 1 }}>
                <Txt v="small">
                  {c.guest_name} → {c.host_name}’s home in {c.city}
                </Txt>
                {c.start && c.end && (
                  <Txt v="caption" color={colors.muted}>
                    {fmtRange(c.start, c.end)} · {c.credits ?? 0} credits
                  </Txt>
                )}
              </View>
              <StatusPill status={c.status} />
            </Row>
          ))}
          <Txt v="small" color={colors.muted}>
            Each member accepts their own leg. The chain works once every leg is confirmed.
          </Txt>
        </Card>
      )}

      {!ended && (
        <Card style={{ gap: 14 }}>
          <Txt v="h3">Progress</Txt>
          <View style={{ gap: 10 }}>
            {steps.map((s, i) => (
              <Row key={s.label} gap={10}>
                <View style={[styles.dot, s.done && styles.dotDone]}>
                  {s.done ? <Ionicons name="checkmark" size={13} color={colors.white} /> : <Txt v="caption" color={colors.faint}>{i + 1}</Txt>}
                </View>
                <Txt v="medium" color={s.done ? colors.ink : colors.muted}>
                  {s.label}
                </Txt>
              </Row>
            ))}
          </View>
        </Card>
      )}

      <ErrorNote text={error} />

      {swap.status === 'chain_proposed' && swap.chain_id && (
        <Card style={{ gap: 12 }}>
          <Txt v="h3">Chain swap awaiting all members</Txt>
          <Txt v="small" color={colors.muted}>
            Credits are held atomically only after every member in this chain consents. You can consent or decline the proposal below.
          </Txt>
          <Row gap={10}>
            <Button
              title="Decline chain"
              variant="outline"
              style={{ flex: 1 }}
              loading={busy === 'chain_decline'}
              onPress={async () => {
                setBusy('chain_decline');
                setError(null);
                try {
                  await api.post(`/chains/${swap.chain_id}/decline`);
                  await swapQ.reload();
                  await refresh();
                } catch (e) {
                  setError(errorText(e));
                } finally {
                  setBusy(null);
                }
              }}
            />
            {!iSigned && (
              <Button
                title="Consent to chain"
                icon="checkmark"
                style={{ flex: 1 }}
                loading={busy === 'chain_consent'}
                onPress={async () => {
                  setBusy('chain_consent');
                  setError(null);
                  try {
                    await api.post(`/chains/${swap.chain_id}/consent`);
                    await swapQ.reload();
                    await refresh();
                  } catch (e) {
                    setError(errorText(e));
                  } finally {
                    setBusy(null);
                  }
                }}
              />
            )}
          </Row>
        </Card>
      )}

      {swap.status === 'pending' && !isGuest && (
        <Card style={{ gap: 12 }}>
          <Txt v="h3">{swap.guest.name} wants to stay</Txt>
          <Txt v="small" color={colors.muted}>
            Accepting holds {swap.credits} credits from their balance. You receive them when they check out.
          </Txt>
          <Row gap={10}>
            <Button title="Decline" variant="outline" style={{ flex: 1 }} loading={busy === 'decline'} onPress={() => act('decline', 'Declined')} />
            <Button title="Accept" icon="checkmark" style={{ flex: 1 }} loading={busy === 'accept'} onPress={() => act('accept', 'Accepted')} />
          </Row>
        </Card>
      )}
      {swap.status === 'pending' && isGuest && (
        <Card style={{ gap: 12 }}>
          <Txt v="h3">Waiting for {swap.host.name.split(' ')[0]}</Txt>
          <Txt v="small" color={colors.muted}>
            Credits are only held once they accept. Send a message below to introduce yourself.
          </Txt>
          <Button title="Withdraw request" variant="danger" loading={busy === 'cancel'} onPress={cancel} />
        </Card>
      )}

      {swap.status === 'accepted' && (
        <Card style={{ gap: 14 }}>
          <Row gap={8}>
            <Ionicons name="document-text" size={20} color={colors.teal} />
            <Txt v="h3">Stay agreement</Txt>
          </Row>
          <Txt v="small" color={colors.muted}>
            {swap.guest.name} stays at {swap.host.name}’s home {fmtRange(swap.start, swap.end)} for {swap.credits} credits. Both agree to the house rules, the community rules and the
            cancellation policy. Problems are reported in SwapNest within 72 hours of checkout.
          </Txt>
          <RulesList rules={swap.house_rules} note={swap.house_rules_note} />
          <Divider />
          <Row gap={8} style={{ flexWrap: 'wrap' }}>
            <Chip tone={swap.guest_signed ? 'mint' : 'gray'} icon={swap.guest_signed ? 'checkmark-circle' : 'ellipse-outline'} label={`Guest ${swap.guest_signed ? 'signed' : 'not signed'}`} />
            <Chip tone={swap.host_signed ? 'mint' : 'gray'} icon={swap.host_signed ? 'checkmark-circle' : 'ellipse-outline'} label={`Host ${swap.host_signed ? 'signed' : 'not signed'}`} />
          </Row>
          {!iSigned && <Button title="Sign agreement" icon="create-outline" variant="dark" loading={busy === 'sign'} onPress={() => act('sign', 'Signed')} />}
          {iSigned && !theySigned && (
            <Txt v="small" color={colors.muted}>
              Waiting for {other.name.split(' ')[0]} to sign.
            </Txt>
          )}
        </Card>
      )}

      {swap.status === 'accepted' && isGuest && swap.guest_signed && swap.host_signed && !swap.checkout_done && (
        <Button
          title={swap.checkin_done ? 'Check out' : 'Check in'}
          icon={swap.checkin_done ? 'log-out-outline' : 'key-outline'}
          loading={busy === 'checkin' || busy === 'checkout'}
          onPress={() => act(swap.checkin_done ? 'checkout' : 'checkin', 'Done')}
        />
      )}
      {swap.status === 'accepted' && !isGuest && swap.checkout_done && (
        <Card style={{ gap: 12 }}>
          <Txt v="h3">{swap.guest.name.split(' ')[0]} checked out</Txt>
          <Txt v="small" color={colors.muted}>
            Check your home. If everything is fine, release the {swap.credits} credits. If not, report a problem first.
          </Txt>
          <Button title={`Release ${swap.credits} credits`} icon="sparkles" loading={busy === 'complete'} onPress={() => act('complete', 'Completed')} />
        </Card>
      )}
      {swap.status === 'accepted' && isGuest && swap.checkout_done && (
        <Card>
          <Txt v="small" color={colors.muted}>
            Thanks for checking out. {swap.host.name.split(' ')[0]} will confirm the home and release the credits.
          </Txt>
        </Card>
      )}

      {swap.status === 'completed' && !swap.reviewed && (
        <Card style={{ gap: 12 }}>
          <Txt v="h3">How was it?</Txt>
          <Txt v="small" color={colors.muted}>
            Reviews build trust for everyone. {isGuest ? 'Rate the home and host.' : 'Rate your guest.'}
          </Txt>
          <Button title="Leave a review" icon="star" variant="dark" onPress={() => setReviewOpen(true)} />
        </Card>
      )}

      {ended && (
        <Card>
          <Txt v="medium" color={colors.muted}>
            {swap.status === 'declined'
              ? 'The host declined this request. No credits were taken.'
              : swap.refund
                ? `Cancelled. ${swap.refund} credits were refunded to ${swap.guest.name.split(' ')[0]}.`
                : 'This swap was cancelled.'}
          </Txt>
        </Card>
      )}

      {(swap.reports?.length ?? 0) > 0 && (
        <Card style={{ gap: 10 }}>
          <Txt v="h3">Reports</Txt>
          {swap.reports?.map((r) => (
            <View key={r.id} style={styles.note}>
              <Row style={{ justifyContent: 'space-between' }}>
                <Txt v="label">{REPORT_KINDS.find((k) => k[0] === r.kind)?.[1] ?? r.kind}</Txt>
                <Chip tone="gold" label={r.status} />
              </Row>
              <Txt v="small" color={colors.muted}>
                {r.description}
                {r.amount_claimed ? ` · ${r.amount_claimed} credits claimed` : ''}
              </Txt>
            </View>
          ))}
        </Card>
      )}

      <Row gap={10} style={{ flexWrap: 'wrap' }}>
        {swap.status === 'accepted' && !swap.checkin_done && (
          <Button small variant="danger" title={isGuest ? 'Cancel stay' : 'Cancel as host'} icon="close" loading={busy === 'cancel'} onPress={cancel} />
        )}
        {(swap.status === 'accepted' || swap.status === 'completed') && (
          <Button small variant="outline" title="Report a problem" icon="flag-outline" onPress={() => setReportOpen(true)} />
        )}
        <Button small variant="ghost" title="Policies" icon="information-circle-outline" onPress={() => router.push({ pathname: '/policies', params: { section: 'damage' } })} />
      </Row>

      <View style={{ gap: 12 }}>
        <Txt v="h2">Messages</Txt>
        {(msgQ.data ?? []).length === 0 && (
          <Txt v="small" color={colors.muted}>
            No messages yet. Keep all swap conversations here so there’s a record.
          </Txt>
        )}
        {(msgQ.data ?? []).map((m) => (
          <View key={m.id} style={[styles.bubble, m.mine ? styles.mine : styles.theirs]}>
            <Txt color={m.mine ? colors.white : colors.ink}>{m.body}</Txt>
          </View>
        ))}
        <Row gap={8} style={styles.composer}>
          <TextInput value={draft} onChangeText={setDraft} placeholder={`Message ${other.name.split(' ')[0]}`} placeholderTextColor={colors.faint} style={styles.composerInput} onSubmitEditing={sendMessage} />
          <Pressable accessibilityLabel="send message" onPress={sendMessage} style={styles.send}>
            <Ionicons name="send" size={18} color={colors.white} />
          </Pressable>
        </Row>
      </View>

      <ReportSheet
        visible={reportOpen}
        onClose={() => setReportOpen(false)}
        onSubmit={async (body) => {
          swapQ.setData(await api.post<Swap>(`/swaps/${swap.id}/report`, body));
          setReportOpen(false);
          notify('Report sent', 'SwapNest support will review it with both of you.');
        }}
      />
      <ReviewSheet
        visible={reviewOpen}
        name={isGuest ? swap.home.title : swap.guest.name}
        onClose={() => setReviewOpen(false)}
        onSubmit={async (body) => {
          swapQ.setData(await api.post<Swap>(`/swaps/${swap.id}/review`, body));
          setReviewOpen(false);
        }}
      />
    </Screen>
  );
}

function ReportSheet({ visible, onClose, onSubmit }: { visible: boolean; onClose: () => void; onSubmit: (b: object) => Promise<void> }) {
  const [kind, setKind] = useState<string>('damage');
  const [description, setDescription] = useState('');
  const [amount, setAmount] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  return (
    <Sheet visible={visible} title="Report a problem" onClose={onClose}>
      <Row gap={8} style={{ flexWrap: 'wrap' }}>
        {REPORT_KINDS.map(([k, label]) => (
          <Chip key={k} label={label} selected={kind === k} onPress={() => setKind(k)} />
        ))}
      </Row>
      <Field label="What happened?" value={description} onChangeText={setDescription} multiline placeholder="Describe the issue. Add photos in messages." />
      <Field label="Credits to claim (optional)" value={amount} onChangeText={(t) => setAmount(t.replace(/\D/g, ''))} keyboardType="number-pad" placeholder="0" />
      <ErrorNote text={error} />
      <Button
        title="Send report"
        icon="flag"
        loading={busy}
        disabled={description.trim().length < 5}
        onPress={async () => {
          setBusy(true);
          setError(null);
          try {
            await onSubmit({ kind, description: description.trim(), amount_claimed: Number(amount) || 0 });
            setDescription('');
            setAmount('');
          } catch (e) {
            setError(errorText(e));
          } finally {
            setBusy(false);
          }
        }}
      />
    </Sheet>
  );
}

function ReviewSheet({ visible, name, onClose, onSubmit }: { visible: boolean; name: string; onClose: () => void; onSubmit: (b: object) => Promise<void> }) {
  const [rating, setRating] = useState(5);
  const [body, setBody] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  return (
    <Sheet visible={visible} title={`Review ${name}`} onClose={onClose}>
      <Stars value={rating} size={34} onChange={setRating} />
      <Field label="Your review" value={body} onChangeText={setBody} multiline placeholder="What made this stay great? Anything to improve?" />
      <ErrorNote text={error} />
      <Button
        title="Post review"
        loading={busy}
        onPress={async () => {
          setBusy(true);
          setError(null);
          try {
            await onSubmit({ rating, body: body.trim() });
          } catch (e) {
            setError(errorText(e));
          } finally {
            setBusy(false);
          }
        }}
      />
    </Sheet>
  );
}

const styles = StyleSheet.create({
  note: { backgroundColor: colors.bg, borderRadius: radius.md, padding: 12, marginTop: 12, gap: 4 },
  dot: { width: 24, height: 24, borderRadius: 12, borderWidth: 1.5, borderColor: colors.line, alignItems: 'center', justifyContent: 'center' },
  dotDone: { backgroundColor: colors.teal, borderColor: colors.teal },
  bubble: { maxWidth: '80%', paddingHorizontal: 14, paddingVertical: 10, borderRadius: 18 },
  mine: { alignSelf: 'flex-end', backgroundColor: colors.teal, borderBottomRightRadius: 6 },
  theirs: { alignSelf: 'flex-start', backgroundColor: colors.card, borderBottomLeftRadius: 6 },
  composer: { backgroundColor: colors.card, borderRadius: 999, padding: 6, paddingLeft: 18, borderWidth: 1, borderColor: colors.line },
  composerInput: { flex: 1, fontFamily: fonts.medium, fontSize: 15, color: colors.ink, paddingVertical: 8 },
  send: { width: 40, height: 40, borderRadius: 20, backgroundColor: colors.orange, alignItems: 'center', justifyContent: 'center' },
});
