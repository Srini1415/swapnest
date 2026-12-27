import Ionicons from '@expo/vector-icons/Ionicons';
import { router, useLocalSearchParams } from 'expo-router';
import { View } from 'react-native';

import { BackHeader } from '@/components/BackHeader';
import { HomeCard } from '@/components/HomeCard';
import { Avatar, Card, Chip, ErrorNote, Loading, Row, Screen, Section, Stars, Txt } from '@/components/ui';
import { useLoad } from '@/hooks/useLoad';
import { api } from '@/lib/api';
import { plural, shortDate } from '@/lib/format';
import { colors } from '@/lib/theme';
import type { PublicProfile } from '@/lib/types';

export default function Member() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { data: u, error } = useLoad(() => api.get<PublicProfile>(`/users/${id}`), [id]);

  return (
    <Screen>
      <BackHeader title={u?.name ?? 'Member'} />
      <ErrorNote text={error} />
      {!u ? (
        <Loading />
      ) : (
        <>
          <Card style={{ alignItems: 'center', gap: 8 }}>
            <Avatar uri={u.avatar_url} size={88} />
            <Row gap={6}>
              <Txt v="h2">{u.name}</Txt>
              {u.verified && <Ionicons name="checkmark-circle" size={20} color={colors.teal} />}
            </Row>
            <Txt color={colors.muted}>
              {u.city ? `${u.city} · ` : ''}Member since {shortDate(u.member_since)}
            </Txt>
            <Row gap={16}>
              <Row gap={4}>
                <Stars value={Math.round(u.rating ?? 0)} />
                <Txt v="small" color={colors.muted}>
                  {u.rating ? u.rating.toFixed(1) : 'New'} ({u.review_count})
                </Txt>
              </Row>
              <Txt v="small" color={colors.muted}>
                {plural(u.completed_swaps, 'swap')} completed
              </Txt>
            </Row>
            {!!u.bio && <Txt center>{u.bio}</Txt>}
            {u.circles.length > 0 && (
              <Row gap={6} style={{ flexWrap: 'wrap', justifyContent: 'center' }}>
                {u.circles.map((c) => (
                  <Chip key={c.id} tone="mint" icon={c.private ? 'lock-closed' : 'people'} label={c.name} />
                ))}
              </Row>
            )}
          </Card>
          <Section title={`Homes (${u.homes.length})`}>
            {u.homes.length === 0 && <Txt color={colors.muted}>No active homes.</Txt>}
            {u.homes.map((h) => (
              <HomeCard key={h.id} home={h} onPress={() => router.push({ pathname: '/home/[id]', params: { id: h.id } })} />
            ))}
          </Section>
          <Section title="Reviews">
            {u.reviews.length === 0 && <Txt color={colors.muted}>No reviews yet.</Txt>}
            {u.reviews.map((r) => (
              <Card key={r.id} style={{ gap: 6 }}>
                <Row style={{ justifyContent: 'space-between' }}>
                  <Txt v="h3">{r.author_name}</Txt>
                  <Stars value={r.rating} />
                </Row>
                {!!r.body && (
                  <View>
                    <Txt>{r.body}</Txt>
                  </View>
                )}
              </Card>
            ))}
          </Section>
        </>
      )}
    </Screen>
  );
}
