import Ionicons from '@expo/vector-icons/Ionicons';
import { Image } from 'expo-image';
import { router } from 'expo-router';
import { useState } from 'react';
import { Pressable, View } from 'react-native';

import { RangePicker, defaultWindow } from '@/components/RangePicker';
import { Sheet } from '@/components/Sheet';
import { Avatar, Button, Card, Chip, ErrorNote, Field, Loading, Row, Screen, Section, Txt, type IconName } from '@/components/ui';
import { useLoad } from '@/hooks/useLoad';
import { api } from '@/lib/api';
import { useAuth, useMe } from '@/lib/auth';
import { fmtRange } from '@/lib/format';
import { confirm, errorText } from '@/lib/notify';
import { colors, radius } from '@/lib/theme';
import type { Home, Me } from '@/lib/types';

export default function Profile() {
  const me = useMe();
  const { logout, setUser } = useAuth();
  const { data: homes, error, reload, refreshing, setData } = useLoad(() => api.get<Home[]>('/homes/mine'));
  const [editing, setEditing] = useState(false);
  const [windowFor, setWindowFor] = useState<Home | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const run = async (fn: () => Promise<void>) => {
    setErr(null);
    try {
      await fn();
    } catch (e) {
      setErr(errorText(e));
    }
  };

  const replaceHome = (h: Home) => setData((list) => (list ?? []).map((x) => (x.id === h.id ? { ...x, ...h } : x)));

  return (
    <Screen refreshing={refreshing} onRefresh={() => reload(true)}>
      <Card style={{ alignItems: 'center', gap: 8, marginTop: 12 }}>
        <Avatar uri={me.avatar_url} size={84} />
        <Row gap={6}>
          <Txt v="h2">{me.name}</Txt>
          {me.verified && <Ionicons name="checkmark-circle" size={20} color={colors.teal} />}
        </Row>
        <Txt color={colors.muted}>
          {me.email}
          {me.city ? ` · ${me.city}` : ''}
        </Txt>
        {!!me.bio && <Txt center>{me.bio}</Txt>}
        <Row gap={8}>
          <Button small variant="outline" icon="create-outline" title="Edit profile" onPress={() => setEditing(true)} />
          {!me.verified && (
            <Button small variant="light" icon="shield-checkmark-outline" title="Verify ID" onPress={() => run(async () => setUser(await api.post<Me>('/me/verify')))} />
          )}
        </Row>
      </Card>

      <Row gap={10}>
        <Stat label="Credits" value={String(me.credits)} onPress={() => router.push('/credits')} />
        <Stat label="Homes" value={String(homes?.length ?? '–')} />
        <Stat label="Rating" value={me.rating ? `${me.rating.toFixed(1)} (${me.review_count})` : 'New'} />
        <Stat label="Swaps" value={String(me.completed_swaps)} />
      </Row>
      <ErrorNote text={err ?? error} />

      <Section title="My homes" action={<Button small variant="light" icon="add" title="List a home" onPress={() => router.push('/listing/new')} />}>
        {!homes ? (
          <Loading />
        ) : homes.length === 0 ? (
          <Txt color={colors.muted}>List your home so other members can stay while you travel.</Txt>
        ) : (
          homes.map((h) => (
            <Card key={h.id} style={{ gap: 10 }}>
              <Pressable onPress={() => router.push({ pathname: '/home/[id]', params: { id: h.id } })}>
                <Row gap={12}>
                  <Image source={h.photos[0] ? { uri: h.photos[0] } : undefined} style={{ width: 64, height: 64, borderRadius: radius.md, backgroundColor: colors.tealSoft }} contentFit="cover" />
                  <View style={{ flex: 1 }}>
                    <Txt v="h3" numberOfLines={1}>
                      {h.title}
                    </Txt>
                    <Txt v="small" color={colors.muted}>
                      {h.city}
                      {h.state ? `, ${h.state}` : ''} · {h.credits_per_night} credits/night
                    </Txt>
                  </View>
                  <Chip label={h.active ? 'Listed' : 'Paused'} tone={h.active ? 'mint' : 'gray'} />
                </Row>
              </Pressable>
              <Txt v="label">Away dates</Txt>
              {h.availability.length === 0 && (
                <Txt v="small" color={colors.muted}>
                  No away dates, so this home won’t show in search.
                </Txt>
              )}
              <Row gap={6} style={{ flexWrap: 'wrap' }}>
                {h.availability.map((a) => (
                  <Chip
                    key={a.id}
                    icon="close"
                    label={fmtRange(a.start, a.end)}
                    tone="mint"
                    onPress={() =>
                      run(async () => {
                        if (await confirm('Remove away dates?', fmtRange(a.start, a.end), 'Remove'))
                          replaceHome(await api.del<Home>(`/homes/${h.id}/availability/${a.id}`));
                      })
                    }
                  />
                ))}
                <Chip icon="add" label="Add dates" tone="orange" onPress={() => setWindowFor(h)} />
              </Row>
              <Button
                small
                variant="ghost"
                icon={h.active ? 'pause-circle-outline' : 'play-circle-outline'}
                title={h.active ? 'Pause listing' : 'Resume listing'}
                onPress={() => run(async () => replaceHome(await api.patch<Home>(`/homes/${h.id}`, { active: !h.active })))}
              />
            </Card>
          ))
        )}
      </Section>

      <Card style={{ gap: 0, paddingVertical: 4 }}>
        <LinkRow icon="wallet-outline" label="Credits & history" onPress={() => router.push('/credits')} />
        <LinkRow icon="document-text-outline" label="Rules & policies" onPress={() => router.push('/policies')} />
        <LinkRow
          icon="shield-outline"
          label="Sign out all devices"
          onPress={() =>
            run(async () => {
              await api.post('/auth/logout-all');
              await logout();
            })
          }
        />
        <LinkRow icon="log-out-outline" label="Sign out" onPress={() => void logout()} />
        <LinkRow
          icon="trash-outline"
          label="Delete account"
          danger
          onPress={() =>
            run(async () => {
              if (
                await confirm(
                  'Permanently delete account?',
                  'This immediately revokes all sessions, anonymizes your profile, cancels active community posts, and deletes uploaded photos.',
                  'Delete account',
                )
              ) {
                await api.post('/me/deletion-request', { reason: 'User requested deletion in Settings' });
                await logout();
              }
            })
          }
        />
      </Card>

      <EditSheet visible={editing} me={me} onClose={() => setEditing(false)} onSaved={setUser} />
      <WindowSheet home={windowFor} onClose={() => setWindowFor(null)} onSaved={replaceHome} />
    </Screen>
  );
}

function Stat({ label, value, onPress }: { label: string; value: string; onPress?: () => void }) {
  return (
    <Card onPress={onPress} style={{ flex: 1, alignItems: 'center', gap: 2, paddingHorizontal: 6 }}>
      <Txt v="h3" numberOfLines={1}>
        {value}
      </Txt>
      <Txt v="caption" color={colors.muted}>
        {label}
      </Txt>
    </Card>
  );
}

function LinkRow({ icon, label, onPress, danger }: { icon: IconName; label: string; onPress: () => void; danger?: boolean }) {
  const c = danger ? colors.red : colors.ink;
  return (
    <Pressable onPress={onPress} accessibilityRole="button">
      <Row gap={12} style={{ paddingVertical: 14 }}>
        <Ionicons name={icon} size={20} color={danger ? colors.red : colors.teal} />
        <Txt v="medium" color={c} style={{ flex: 1 }}>
          {label}
        </Txt>
        <Ionicons name="chevron-forward" size={18} color={colors.faint} />
      </Row>
    </Pressable>
  );
}

function EditSheet({ visible, me, onClose, onSaved }: { visible: boolean; me: Me; onClose: () => void; onSaved: (u: Me) => void }) {
  const [form, setForm] = useState({ name: me.name, city: me.city, bio: me.bio, avatar_url: me.avatar_url });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const save = async () => {
    setBusy(true);
    setErr(null);
    try {
      onSaved(await api.patch<Me>('/me', form));
      onClose();
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Sheet visible={visible} title="Edit profile" onClose={onClose}>
      <Field label="Name" value={form.name} onChangeText={(name) => setForm({ ...form, name })} />
      <Field label="City" value={form.city} onChangeText={(city) => setForm({ ...form, city })} />
      <Field label="About you" multiline value={form.bio} onChangeText={(bio) => setForm({ ...form, bio })} />
      <Field label="Photo URL" autoCapitalize="none" value={form.avatar_url} onChangeText={(avatar_url) => setForm({ ...form, avatar_url })} />
      <ErrorNote text={err} />
      <Button title="Save" loading={busy} disabled={!form.name.trim()} onPress={save} />
    </Sheet>
  );
}

function WindowSheet({ home, onClose, onSaved }: { home: Home | null; onClose: () => void; onSaved: (h: Home) => void }) {
  const [range, setRange] = useState<[string | null, string | null]>(defaultWindow());
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const save = async () => {
    if (!home || !range[0] || !range[1]) return;
    setBusy(true);
    setErr(null);
    try {
      onSaved(await api.post<Home>(`/homes/${home.id}/availability`, { start: range[0], end: range[1], min_nights: 2 }));
      onClose();
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Sheet visible={!!home} title="Add away dates" onClose={onClose}>
      <Txt color={colors.muted}>Pick the dates your home will be free.</Txt>
      <RangePicker start={range[0]} end={range[1]} onChange={(s, e) => setRange([s, e])} />
      <ErrorNote text={err} />
      <Button title={range[0] && range[1] ? `Add ${fmtRange(range[0], range[1])}` : 'Pick an end date'} loading={busy} disabled={!range[1]} onPress={save} />
    </Sheet>
  );
}
