import Ionicons from '@expo/vector-icons/Ionicons';
import { router } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { defaultWindow, RangePicker } from '@/components/RangePicker';
import { Sheet } from '@/components/Sheet';
import { Avatar, Button, Card, Empty, ErrorNote, Field, Loading, Row, Screen, Section, Stepper, Txt } from '@/components/ui';
import { useLoad } from '@/hooks/useLoad';
import { api } from '@/lib/api';
import { fmtRange, plural } from '@/lib/format';
import { errorText, notify } from '@/lib/notify';
import { colors } from '@/lib/theme';
import type { Chain, Wish } from '@/lib/types';

export default function Matches() {
  const wishes = useLoad(() => api.get<Wish[]>('/wishes'));
  const chains = useLoad(() => api.get<Chain[]>('/chains'));
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState<number | null>(null);

  const propose = async (chain: Chain, i: number) => {
    setBusy(i);
    try {
      await api.post('/chains/propose', {
        steps: chain.steps.map((s) => ({ home_id: s.home.id, guest_id: s.guest.id, start: s.start, end: s.end })),
        note: `${chain.size}-way swap chain proposed on SwapNest`,
      });
      notify('Chain proposed', 'Every member gets a request for their leg.');
      router.push('/swaps');
    } catch (e) {
      notify('Could not propose', errorText(e));
    } finally {
      setBusy(null);
    }
  };

  return (
    <Screen refreshing={wishes.refreshing} onRefresh={() => { void wishes.reload(true); void chains.reload(); }}>
      <View style={{ gap: 4, paddingTop: 12 }}>
        <Txt v="h1">Matches</Txt>
        <Txt color={colors.muted}>Tell us where you want to go. We find chains where everyone gets the trip they want.</Txt>
      </View>

      <Section title="Where you want to go" action={<Button small title="Add" icon="add" variant="light" onPress={() => setOpen(true)} />}>
        <ErrorNote text={wishes.error} />
        {!wishes.data ? (
          <Loading />
        ) : wishes.data.length === 0 ? (
          <Empty icon="airplane-outline" title="No trip wishes yet" body="Add a city and a date range to get matched." />
        ) : (
          wishes.data.map((w) => (
            <Card key={w.id}>
              <Row gap={12}>
                <Ionicons name="location" size={22} color={colors.orange} />
                <View style={{ flex: 1 }}>
                  <Txt v="h3">{w.city}</Txt>
                  <Txt v="small" color={colors.muted}>
                    {plural(w.nights, 'night')} between {fmtRange(w.earliest, w.latest)}
                  </Txt>
                </View>
                <Button small variant="ghost" title="Remove" onPress={async () => { await api.del(`/wishes/${w.id}`); void wishes.reload(); void chains.reload(); }} />
              </Row>
            </Card>
          ))
        )}
      </Section>

      <Section title="Swap chains for you">
        <ErrorNote text={chains.error} />
        {!chains.data ? (
          <Loading />
        ) : chains.data.length === 0 ? (
          <Empty icon="git-network-outline" title="No chains yet" body="Chains appear when other members want to visit your city while you visit theirs." />
        ) : (
          chains.data.map((c, i) => (
            <Card key={i} style={{ gap: 14 }}>
              <Row gap={8}>
                <Ionicons name="git-network" size={20} color={colors.orange} />
                <Txt v="h3">{c.size}-way swap</Txt>
              </Row>
              {c.steps.map((s) => (
                <Row key={`${s.guest.id}-${s.home.id}`} gap={10}>
                  <Avatar uri={s.guest.avatar_url} size={34} />
                  <View style={{ flex: 1 }}>
                    <Txt v="label">
                      {s.guest.name} → {s.home.city}
                    </Txt>
                    <Txt v="small" color={colors.muted}>
                      {s.host.name}’s {s.home.title} · {fmtRange(s.start, s.end)}
                    </Txt>
                  </View>
                </Row>
              ))}
              <Button title="Propose this chain" icon="paper-plane" loading={busy === i} onPress={() => propose(c, i)} />
            </Card>
          ))
        )}
      </Section>

      <WishSheet visible={open} onClose={() => setOpen(false)} onSaved={() => { setOpen(false); void wishes.reload(); void chains.reload(); }} />
    </Screen>
  );
}

function WishSheet({ visible, onClose, onSaved }: { visible: boolean; onClose: () => void; onSaved: () => void }) {
  const [d0, d1] = defaultWindow(30);
  const [city, setCity] = useState('');
  const [nights, setNights] = useState(5);
  const [start, setStart] = useState<string | null>(d0);
  const [end, setEnd] = useState<string | null>(d1);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  return (
    <Sheet visible={visible} title="Add a trip wish" onClose={onClose}>
      <Field label="City" value={city} onChangeText={setCity} placeholder="New York" />
      <View style={{ gap: 6 }}>
        <Txt v="label">Nights</Txt>
        <Stepper value={nights} onChange={setNights} />
      </View>
      <Txt v="label">Any time between</Txt>
      <RangePicker start={start} end={end} onChange={(s, e) => { setStart(s); setEnd(e); }} />
      <ErrorNote text={error} />
      <Button
        title="Save wish"
        loading={busy}
        disabled={city.trim().length < 2 || !start || !end}
        onPress={async () => {
          setBusy(true);
          setError(null);
          try {
            await api.post('/wishes', { city: city.trim(), nights, earliest: start, latest: end });
            setCity('');
            onSaved();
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
