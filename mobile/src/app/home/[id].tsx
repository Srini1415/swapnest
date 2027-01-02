import Ionicons from '@expo/vector-icons/Ionicons';
import { Image } from 'expo-image';
import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, useWindowDimensions, View } from 'react-native';
import { SafeAreaView, useSafeAreaInsets } from 'react-native-safe-area-context';

import { RulesList } from '@/components/RulesList';
import { Avatar, Button, Card, Check, Chip, Divider, ErrorNote, Field, IconCircle, Loading, Row, Stars, Stepper, Txt } from '@/components/ui';
import { useLoad } from '@/hooks/useLoad';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { addDays, daysBetween, fmtRange, parseDate, plural, toIso, today } from '@/lib/format';
import { errorText } from '@/lib/notify';
import { colors, radius } from '@/lib/theme';
import type { Availability, Home, Swap } from '@/lib/types';

function initialStart(w: Availability, hint?: string): string {
  const floor = toIso(today());
  let s = w.start < floor ? floor : w.start;
  if (hint && hint >= s && hint < w.end) s = hint;
  return s;
}

export default function HomeDetail() {
  const params = useLocalSearchParams<{ id: string; nights?: string; start?: string }>();
  const { user, refresh } = useAuth();
  const insets = useSafeAreaInsets();
  const { width } = useWindowDimensions();
  const { data: home, error } = useLoad(() => api.get<Home>(`/homes/${params.id}`), [params.id]);

  const [windowId, setWindowId] = useState<number | null>(null);
  const [nights, setNights] = useState(Number(params.nights) || 5);
  const [startPick, setStart] = useState<string | null>(null);
  const [note, setNote] = useState('');
  const [agree, setAgree] = useState(false);
  const [busy, setBusy] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);
  const [photo, setPhoto] = useState(0);

  const upcoming = (home?.availability ?? []).filter((a) => a.end > toIso(today()));
  const hint = params.start;
  const hintEnd = hint ? toIso(addDays(parseDate(hint), nights)) : null;
  const win =
    upcoming.find((a) => a.id === windowId) ??
    upcoming.find((a) => hint && hintEnd && hint >= a.start && hintEnd <= a.end && nights >= a.min_nights) ??
    upcoming.find((a) => hint && hint >= a.start && hint < a.end) ??
    upcoming[0] ??
    null;
  const start = startPick ?? (win ? initialStart(win, hint) : null);


  if (error) return <SafeAreaView style={{ flex: 1, padding: 20 }}><ErrorNote text={error} /></SafeAreaView>;
  if (!home || !user) return <Loading />;

  const mine = home.owner_id === user.id;
  const maxNights = win && start ? daysBetween(parseDate(start), parseDate(win.end)) : 1;
  const n = Math.max(1, Math.min(nights, maxNights));
  const end = start ? toIso(addDays(parseDate(start), n)) : null;
  const total = n * home.credits_per_night;
  const short = total > user.credits;
  const photoWidth = Math.min(width, 760);

  const shiftStart = (delta: number) => {
    if (!win || !start) return;
    const s = toIso(addDays(parseDate(start), delta));
    const floor = initialStart(win);
    if (s < floor || toIso(addDays(parseDate(s), 1)) > win.end) return;
    setStart(s);
  };

  const send = async () => {
    if (!start || !end) return;
    setBusy(true);
    setSendError(null);
    try {
      const swap = await api.post<Swap>('/swaps', { home_id: home.id, start, end, note, accept_rules: agree });
      await refresh();
      router.replace({ pathname: '/swap/[id]', params: { id: swap.id } });
    } catch (e) {
      setSendError(errorText(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <View style={{ flex: 1, backgroundColor: colors.bg }}>
      <ScrollView contentContainerStyle={{ paddingBottom: 60 }}>
        <View style={{ width: photoWidth, alignSelf: 'center', height: 340 }}>
          <ScrollView
            horizontal
            pagingEnabled
            showsHorizontalScrollIndicator={false}
            onMomentumScrollEnd={(e) => setPhoto(Math.round(e.nativeEvent.contentOffset.x / photoWidth))}>
            {(home.photos.length ? home.photos : ['']).map((p, i) => (
              <Image key={`${p}${i}`} source={p ? { uri: p } : undefined} style={{ width: photoWidth, height: 340, backgroundColor: colors.tealSoft }} contentFit="cover" />
            ))}
          </ScrollView>
          <Row style={[styles.heroBar, { top: insets.top + 10 }]}>
            <IconCircle light name="chevron-back" onPress={() => (router.canGoBack() ? router.back() : router.replace('/'))} />
            {home.photos.length > 1 && <Chip tone="white" label={`${photo + 1} / ${home.photos.length}`} />}
          </Row>
        </View>

        <View style={styles.body}>
          <View style={{ gap: 8 }}>
            <Row gap={6} style={{ flexWrap: 'wrap' }}>
              <Chip tone="mint" icon="location" label={[home.city, home.state].filter(Boolean).join(', ')} />
              {home.car_included && <Chip tone="gold" icon="car-sport" label="Car included" />}
              {home.pet_care && <Chip tone="orange" icon="paw" label="Pet sitting swap" />}
              {home.insured && <Chip tone="mint" icon="shield-checkmark" label="Insured" />}
            </Row>
            <Txt v="h1">{home.title}</Txt>
            <Row gap={8} style={{ flexWrap: 'wrap' }}>
              {home.rating !== null && (
                <Row gap={4}>
                  <Ionicons name="star" size={14} color={colors.gold} />
                  <Txt v="label">
                    {home.rating.toFixed(1)} · {plural(home.review_count, 'review')}
                  </Txt>
                </Row>
              )}
              <Txt v="small" color={colors.muted}>
                {plural(home.bedrooms, 'bedroom')} · {plural(home.bathrooms, 'bath')} · sleeps {home.sleeps}
              </Txt>
            </Row>
          </View>

          {home.owner && (
            <Card onPress={() => router.push({ pathname: '/user/[id]', params: { id: home.owner_id } })}>
              <Row gap={12}>
                <Avatar uri={home.owner.avatar_url} size={52} />
                <View style={{ flex: 1, gap: 2 }}>
                  <Row gap={6}>
                    <Txt v="h3">Hosted by {home.owner.name}</Txt>
                    {home.owner.verified && <Ionicons name="checkmark-circle" size={16} color={colors.teal} />}
                  </Row>
                  <Txt v="small" color={colors.muted} numberOfLines={2}>
                    {home.owner.bio || `${plural(home.owner.completed_swaps, 'completed swap')}`}
                  </Txt>
                </View>
                <Ionicons name="chevron-forward" size={18} color={colors.faint} />
              </Row>
              {home.owner.circles.length > 0 && (
                <Row gap={6} style={{ flexWrap: 'wrap', marginTop: 12 }}>
                  {home.owner.circles.map((c) => (
                    <Chip key={c.id} tone="mint" icon={c.private ? 'lock-closed-outline' : 'people-outline'} label={c.name} />
                  ))}
                </Row>
              )}
            </Card>
          )}

          {!!home.description && (
            <View style={{ gap: 8 }}>
              <Txt v="h2">About this home</Txt>
              <Txt color={colors.muted}>{home.description}</Txt>
            </View>
          )}

          {home.amenities.length > 0 && (
            <View style={{ gap: 10 }}>
              <Txt v="h2">What’s here</Txt>
              <Row gap={8} style={{ flexWrap: 'wrap' }}>
                {home.amenities.map((a) => (
                  <Chip key={a} label={a} icon="checkmark" />
                ))}
              </Row>
            </View>
          )}

          <View style={{ gap: 10 }}>
            <Txt v="h2">House rules</Txt>
            <Card>
              <RulesList rules={home.house_rules} note={home.house_rules_note} />
            </Card>
          </View>

          {mine ? (
            <Card style={{ gap: 12 }}>
              <Txt v="h3">This is your home</Txt>
              <Txt v="small" color={colors.muted}>
                Members can request it during your away windows. Manage your windows on your profile.
              </Txt>
              <Button title="Go to my profile" variant="light" onPress={() => router.push('/profile')} />
            </Card>
          ) : (
            <Card style={{ gap: 16 }}>
              <Row style={{ justifyContent: 'space-between' }}>
                <Txt v="h2">Request a swap</Txt>
                <Txt v="label" color={colors.orange}>
                  {home.credits_per_night} credits / night
                </Txt>
              </Row>
              {upcoming.length === 0 ? (
                <Txt color={colors.muted}>No open dates right now. Add {home.city} to your Matches and we’ll look for a chain.</Txt>
              ) : (
                <>
                  <View style={{ gap: 8 }}>
                    <Txt v="label">When {home.owner?.name.split(' ')[0] ?? 'the host'} is away</Txt>
                    <Row gap={8} style={{ flexWrap: 'wrap' }}>
                      {upcoming.map((a) => (
                        <Chip
                          key={a.id}
                          icon="calendar-outline"
                          label={fmtRange(a.start, a.end)}
                          tone="mint"
                          selected={a.id === win?.id}
                          onPress={() => {
                            setWindowId(a.id);
                            setStart(initialStart(a));
                          }}
                        />
                      ))}
                    </Row>
                  </View>
                  <Row style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
                    <View style={{ gap: 6 }}>
                      <Txt v="label">Nights</Txt>
                      <Stepper value={n} onChange={setNights} max={Math.max(1, maxNights)} />
                    </View>
                    <View style={{ gap: 6 }}>
                      <Txt v="label">Shift check-in</Txt>
                      <Row gap={8}>
                        <IconCircle name="chevron-back" onPress={() => shiftStart(-1)} />
                        <IconCircle name="chevron-forward" onPress={() => shiftStart(1)} />
                      </Row>
                    </View>
                  </Row>
                  {start && end && (
                    <View style={styles.summary}>
                      <Row style={{ justifyContent: 'space-between' }}>
                        <Txt v="medium">{fmtRange(start, end)}</Txt>
                        <Txt v="medium">{plural(n, 'night')}</Txt>
                      </Row>
                      <Divider />
                      <Row style={{ justifyContent: 'space-between' }}>
                        <Txt v="h3">Total</Txt>
                        <Txt v="h3" color={colors.orange}>
                          {total} credits
                        </Txt>
                      </Row>
                      <Txt v="small" color={short ? colors.red : colors.muted}>
                        You have {user.credits} credits{short ? `, ${total - user.credits} short. Host someone to earn more.` : '. Held only when the host accepts.'}
                      </Txt>
                    </View>
                  )}
                  <Field label="Say hello" value={note} onChangeText={setNote} multiline placeholder="Who’s travelling, why you’re visiting, anything the host should know" />
                  <Check checked={agree} onChange={setAgree}>
                    <Txt v="small" color={colors.muted}>
                      I’ll follow the house rules above and I accept the{' '}
                      <Txt v="label" color={colors.teal} style={{ textDecorationLine: 'underline' }} >
                        cancellation policy
                      </Txt>
                      .
                    </Txt>
                  </Check>
                  <Pressable onPress={() => router.push({ pathname: '/policies', params: { section: 'cancellation' } })}>
                    <Txt v="label" color={colors.teal}>
                      Read the cancellation policy
                    </Txt>
                  </Pressable>
                  <ErrorNote text={sendError} />
                  <Button title="Send swap request" icon="paper-plane" onPress={send} loading={busy} disabled={!agree || short || !start} />
                </>
              )}
            </Card>
          )}

          {(home.reviews?.length ?? 0) > 0 && (
            <View style={{ gap: 10 }}>
              <Txt v="h2">Reviews</Txt>
              {home.reviews?.map((r) => (
                <Card key={r.id} style={{ gap: 8 }}>
                  <Row gap={10}>
                    <Avatar uri={r.author.avatar_url} size={34} />
                    <View style={{ flex: 1 }}>
                      <Txt v="label">{r.author.name}</Txt>
                      <Stars value={r.rating} size={12} />
                    </View>
                  </Row>
                  {!!r.body && <Txt color={colors.muted}>{r.body}</Txt>}
                </Card>
              ))}
            </View>
          )}
        </View>
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  heroBar: { position: 'absolute', left: 16, right: 16, justifyContent: 'space-between' },
  body: { padding: 20, gap: 22, marginTop: -28, backgroundColor: colors.bg, borderTopLeftRadius: 28, borderTopRightRadius: 28, width: '100%', maxWidth: 760, alignSelf: 'center' },
  summary: { backgroundColor: colors.bg, borderRadius: radius.md, padding: 14, gap: 10 },
});
