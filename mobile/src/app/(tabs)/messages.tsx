import Ionicons from '@expo/vector-icons/Ionicons';
import { router, useFocusEffect } from 'expo-router';
import { useCallback } from 'react';
import { View } from 'react-native';

import { CategoryBadge } from '@/components/Brand';
import { StatusPill } from '@/components/StatusPill';
import { Avatar, Button, Card, Empty, ErrorNote, Loading, Row, Screen, Section, Txt } from '@/components/ui';
import { useLoad } from '@/hooks/useLoad';
import { api } from '@/lib/api';
import { fmtRange } from '@/lib/format';
import { colors, type CategoryKey } from '@/lib/theme';
import type { CommunityOffer, Swap } from '@/lib/types';

export default function MessagesTab() {
  const { data: swapsData, refreshing: swapsRefreshing, error: swapsError, reload: reloadSwaps } = useLoad(() =>
    api.get<Swap[]>('/swaps'),
  );
  const { data: offersData, refreshing: offersRefreshing, error: offersError, reload: reloadOffers } = useLoad(() =>
    api.get<CommunityOffer[]>('/community/my-offers'),
  );

  const reload = useCallback(
    (refresh = false) => {
      void reloadSwaps(refresh);
      void reloadOffers(refresh);
    },
    [reloadSwaps, reloadOffers],
  );

  useFocusEffect(
    useCallback(() => {
      reload(false);
    }, [reload]),
  );

  const swaps = swapsData ?? [];
  const offers = offersData ?? [];
  const loading = !swapsData && !offersData && !swapsError && !offersError;

  return (
    <Screen refreshing={swapsRefreshing || offersRefreshing} onRefresh={() => reload(true)}>
      <Row style={{ justifyContent: 'space-between', paddingTop: 8 }}>
        <View style={{ flex: 1 }}>
          <Txt v="h1">Messages</Txt>
          <Txt color={colors.muted}>Private participant-only chats for your swaps and community offers.</Txt>
        </View>
        <Button small variant="outline" title="My Activity" onPress={() => router.push('/swaps')} />
      </Row>

      <ErrorNote text={swapsError || offersError} />
      {loading ? (
        <Loading />
      ) : swaps.length === 0 && offers.length === 0 ? (
        <Empty
          icon="chatbubble-ellipses-outline"
          title="No conversations yet"
          body="Open any nearby post or home stay to offer help, request an item, or discuss a swap.">
          <Button title="Explore nearby" onPress={() => router.push('/')} />
        </Empty>
      ) : (
        <>
          {offers.length > 0 && (
            <Section title="Community conversations">
              {offers.map((o) => (
                <Card key={o.id} onPress={() => router.push(`/community/${o.listing_id}`)} style={{ gap: 8 }}>
                  <Row style={{ justifyContent: 'space-between' }}>
                    <CategoryBadge category={(o.listing_type as CategoryKey) || 'help_request'} compact />
                    <Txt v="caption" color={colors.violet}>
                      {o.status}
                    </Txt>
                  </Row>
                  <Txt v="h3">{o.listing_title}</Txt>
                  <Txt v="small" color={colors.muted} numberOfLines={2}>
                    {o.requester.name}: “{o.message}”
                  </Txt>
                </Card>
              ))}
            </Section>
          )}

          {swaps.length > 0 && (
            <Section title="Home exchange chats">
              {swaps.map((s) => {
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
        </>
      )}
    </Screen>
  );
}
