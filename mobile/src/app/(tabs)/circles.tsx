import Ionicons from '@expo/vector-icons/Ionicons';
import { useState } from 'react';
import { View } from 'react-native';

import { Sheet } from '@/components/Sheet';
import { Button, Card, Chip, ErrorNote, Field, Loading, Row, Screen, Section, Toggle, Txt } from '@/components/ui';
import { useLoad } from '@/hooks/useLoad';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { errorText } from '@/lib/notify';
import { colors } from '@/lib/theme';
import type { Circle } from '@/lib/types';

export default function Circles() {
  const { refresh } = useAuth();
  const { data, error, reload, refreshing } = useLoad(() => api.get<Circle[]>('/circles'));
  const [code, setCode] = useState('');
  const [joinError, setJoinError] = useState<string | null>(null);
  const [open, setOpen] = useState(false);

  const run = async (fn: () => Promise<unknown>) => {
    setJoinError(null);
    try {
      await fn();
      await reload();
      await refresh();
    } catch (e) {
      setJoinError(errorText(e));
    }
  };

  const mine = (data ?? []).filter((c) => c.is_member);
  const other = (data ?? []).filter((c) => !c.is_member);

  return (
    <Screen refreshing={refreshing} onRefresh={() => reload(true)}>
      <View style={{ gap: 4, paddingTop: 12 }}>
        <Txt v="h1">Circles</Txt>
        <Txt color={colors.muted}>Swap with people you trust: friends, coworkers, alumni. Filter Explore by circle.</Txt>
      </View>
      <Card style={{ gap: 10 }}>
        <Txt v="h3">Have an invite code?</Txt>
        <Row gap={8}>
          <View style={{ flex: 1 }}>
            <Field value={code} onChangeText={(t) => setCode(t.toUpperCase())} placeholder="e.g. WOLF42" autoCapitalize="characters" />
          </View>
          <Button small title="Join" onPress={() => run(() => api.post('/circles/join', { join_code: code.trim() }).then(() => setCode('')))} disabled={!code.trim()} />
        </Row>
        <ErrorNote text={joinError} />
      </Card>
      <ErrorNote text={error} />
      {!data ? (
        <Loading />
      ) : (
        <>
          <Section title="Your circles" action={<Button small variant="light" icon="add" title="New" onPress={() => setOpen(true)} />}>
            {mine.length === 0 && <Txt color={colors.muted}>You haven’t joined any circles yet.</Txt>}
            {mine.map((c) => (
              <CircleCard key={c.id} circle={c} onToggle={() => run(() => api.post(`/circles/${c.id}/leave`))} />
            ))}
          </Section>
          {other.length > 0 && (
            <Section title="Open circles">
              {other.map((c) => (
                <CircleCard key={c.id} circle={c} onToggle={() => run(() => api.post(`/circles/${c.id}/join`))} />
              ))}
            </Section>
          )}
        </>
      )}
      <NewCircle visible={open} onClose={() => setOpen(false)} onDone={() => { setOpen(false); void reload(); void refresh(); }} />
    </Screen>
  );
}

function CircleCard({ circle, onToggle }: { circle: Circle; onToggle: () => void }) {
  return (
    <Card style={{ gap: 10 }}>
      <Row gap={12}>
        <View style={{ width: 44, height: 44, borderRadius: 22, backgroundColor: colors.tealSoft, alignItems: 'center', justifyContent: 'center' }}>
          <Ionicons name={circle.private ? 'lock-closed' : 'people'} size={20} color={colors.teal} />
        </View>
        <View style={{ flex: 1 }}>
          <Txt v="h3">{circle.name}</Txt>
          <Txt v="small" color={colors.muted}>
            {circle.member_count} members · {circle.home_count} homes
          </Txt>
        </View>
        <Button small variant={circle.is_member ? 'outline' : 'dark'} title={circle.is_member ? 'Leave' : 'Join'} onPress={onToggle} />
      </Row>
      {!!circle.description && <Txt v="small" color={colors.muted}>{circle.description}</Txt>}
      {circle.join_code && <Chip tone="gold" icon="key-outline" label={`Invite code ${circle.join_code}`} />}
    </Card>
  );
}

function NewCircle({ visible, onClose, onDone }: { visible: boolean; onClose: () => void; onDone: () => void }) {
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [priv, setPriv] = useState(true);
  const [error, setError] = useState<string | null>(null);
  return (
    <Sheet visible={visible} title="New circle" onClose={onClose}>
      <Field label="Name" value={name} onChangeText={setName} placeholder="NC State alumni" />
      <Field label="Description" value={description} onChangeText={setDescription} multiline placeholder="Who is this circle for?" />
      <Toggle icon="lock-closed-outline" label="Private" sub="Members join with an invite code" value={priv} onChange={setPriv} />
      <ErrorNote text={error} />
      <Button
        title="Create circle"
        disabled={name.trim().length < 2}
        onPress={async () => {
          try {
            await api.post('/circles', { name: name.trim(), description: description.trim(), private: priv });
            setName('');
            setDescription('');
            onDone();
          } catch (e) {
            setError(errorText(e));
          }
        }}
      />
    </Sheet>
  );
}
