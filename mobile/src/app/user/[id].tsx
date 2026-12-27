import { useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { View } from 'react-native';

import { BackHeader } from '@/components/BackHeader';
import { Avatar, Card, Chip, ErrorNote, Loading, Row, Screen, Section, Txt } from '@/components/ui';
import { api } from '@/lib/api';
import { errorText } from '@/lib/notify';
import { colors } from '@/lib/theme';
import type { ProfilePublic } from '@/lib/types';

export default function MemberProfileScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const [profile, setProfile] = useState<ProfilePublic | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    let active = true;
    api
      .get<ProfilePublic>(`/profiles/${id}`)
      .then((res) => {
        if (active) setProfile(res);
      })
      .catch((e) => {
        if (active) setError(errorText(e));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [id]);

  if (loading) return <Loading />;

  return (
    <Screen>
      <BackHeader title="Neighbor profile" />
      <ErrorNote text={error} />
      {profile && (
        <>
          <Card style={{ gap: 12 }}>
            <Row gap={14}>
              <Avatar uri={profile.avatar_url} size={60} />
              <View style={{ flex: 1, gap: 2 }}>
                <Txt v="h2">{profile.display_name}</Txt>
                <Txt v="small" color={colors.muted}>
                  {[profile.neighborhood, profile.city].filter(Boolean).join(' · ')}
                </Txt>
                <Txt v="small" color={colors.faint}>
                  Member since {new Date(profile.member_since).getFullYear()} · {profile.completed_exchanges_count} completed exchanges
                </Txt>
              </View>
            </Row>
            {!!profile.bio && <Txt v="body">{profile.bio}</Txt>}
          </Card>

          <Section title="Verification signals">
            <Card style={{ gap: 8 }}>
              {profile.verification_signals.length === 0 ? (
                <Txt v="small" color={colors.muted}>
                  No verification signals on file yet.
                </Txt>
              ) : (
                profile.verification_signals.map((sig) => (
                  <Row key={sig.signal_type} style={{ justifyContent: 'space-between' }}>
                    <Txt v="medium">{sig.label}</Txt>
                    <Chip label={sig.status} tone={sig.status === 'verified' ? 'mint' : 'gray'} />
                  </Row>
                ))
              )}
            </Card>
          </Section>
        </>
      )}
    </Screen>
  );
}
