import Ionicons from '@expo/vector-icons/Ionicons';
import { router, useFocusEffect } from 'expo-router';
import { useCallback } from 'react';
import { Pressable, View } from 'react-native';

import { CategoryBadge } from '@/components/Brand';
import { Button, Card, Empty, ErrorNote, Loading, Row, Screen, Section, Txt } from '@/components/ui';
import { useLoad } from '@/hooks/useLoad';
import { api } from '@/lib/api';
import { colors, type CategoryKey } from '@/lib/theme';
import type { SavedItemsResponse } from '@/lib/types';

export default function SavedTab() {
  const savedQ = useLoad(() => api.get<SavedItemsResponse>('/saves'));

  useFocusEffect(
    useCallback(() => {
      void savedQ.reload(false);
    }, [savedQ]),
  );

  const removeSave = async (targetType: 'community' | 'home', targetId: string) => {
    await api.del(`/saves/${targetType}/${targetId}`);
    void savedQ.reload(true);
  };

  const data = savedQ.data;
  const isEmpty = !!data && data.community.length === 0 && data.homes.length === 0;

  return (
    <Screen refreshing={savedQ.refreshing} onRefresh={() => void savedQ.reload(true)}>
      <View style={{ paddingTop: 8, gap: 4 }}>
        <Txt v="h1">Saved</Txt>
        <Txt color={colors.muted}>Your private bookmarks — only visible to you.</Txt>
      </View>

      <ErrorNote text={savedQ.error} />
      {!data && !savedQ.error ? (
        <Loading />
      ) : isEmpty ? (
        <Empty
          icon="bookmark-outline"
          title="Nothing saved yet"
          body="Tap the bookmark icon on any neighborhood post or home stay to save it privately for later.">
          <Button title="Explore nearby" onPress={() => router.push('/')} />
        </Empty>
      ) : (
        <>
          {(data?.community.length ?? 0) > 0 && (
            <Section title="Saved community posts">
              {data!.community.map((c) => (
                <Card key={c.id} onPress={() => router.push(`/community/${c.id}`)} style={{ gap: 6 }}>
                  <Row style={{ justifyContent: 'space-between' }}>
                    <CategoryBadge category={c.listing_type as CategoryKey} compact />
                    <Pressable
                      accessibilityRole="button"
                      accessibilityLabel="Remove bookmark"
                      hitSlop={8}
                      onPress={() => void removeSave('community', c.id)}>
                      <Ionicons name="bookmark" size={18} color={colors.violet} />
                    </Pressable>
                  </Row>
                  <Txt v="h3">{c.title}</Txt>
                  <Txt v="small" color={colors.muted} numberOfLines={2}>
                    {c.description}
                  </Txt>
                  <Txt v="caption" color={colors.muted} style={{ textTransform: 'none' }}>
                    {c.neighborhood ? `${c.neighborhood} · ` : ''}
                    {c.city} · Free
                  </Txt>
                </Card>
              ))}
            </Section>
          )}

          {(data?.homes.length ?? 0) > 0 && (
            <Section title="Saved homes">
              {data!.homes.map((h) => (
                <Card key={h.id} onPress={() => router.push(`/home/${h.id}`)} style={{ gap: 6 }}>
                  <Row style={{ justifyContent: 'space-between' }}>
                    <CategoryBadge category="home" compact />
                    <Pressable
                      accessibilityRole="button"
                      accessibilityLabel="Remove home bookmark"
                      hitSlop={8}
                      onPress={() => void removeSave('home', String(h.id))}>
                      <Ionicons name="bookmark" size={18} color={colors.violet} />
                    </Pressable>
                  </Row>
                  <Txt v="h3">{h.title}</Txt>
                  <Txt v="small" color={colors.muted}>
                    {h.city}, {h.state} · {h.credits_per_night} credits/night
                  </Txt>
                </Card>
              ))}
            </Section>
          )}
        </>
      )}
    </Screen>
  );
}
