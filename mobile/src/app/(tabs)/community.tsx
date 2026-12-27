import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useState } from 'react';
import { ScrollView, View } from 'react-native';

import { CategoryBadge, SearchBar } from '@/components/Brand';
import { Button, Card, Chip, Empty, ErrorNote, Field, Row, Screen, Txt } from '@/components/ui';
import { useLoad } from '@/hooks/useLoad';
import { api, qs } from '@/lib/api';
import { colors, type CategoryKey } from '@/lib/theme';
import type { CommunityListing, CommunityListingType } from '@/lib/types';

const TYPES: { value: '' | CommunityListingType; label: string }[] = [
  { value: '', label: 'All' },
  { value: 'help_request', label: 'Need help' },
  { value: 'help_offer', label: 'Offer help' },
  { value: 'giveaway', label: 'Free item' },
  { value: 'swap', label: 'Item swap' },
  { value: 'borrow', label: 'Borrow' },
  { value: 'lend', label: 'Lend' },
];

export default function CommunityTab() {
  const router = useRouter();
  const [city, setCity] = useState('Charlotte');
  const [zip, setZip] = useState('');
  const [q, setQ] = useState('');
  const [listingType, setListingType] = useState<'' | CommunityListingType>('');

  const { data, refreshing, error, reload } = useLoad(
    () =>
      api.get<CommunityListing[]>(
        `/community/listings${qs({
          city: city.trim() || undefined,
          zip_code: zip.trim() || undefined,
          listing_type: listingType || undefined,
          q: q.trim() || undefined,
        })}`,
      ),
    [city, zip, listingType, q],
  );

  useFocusEffect(
    useCallback(() => {
      reload();
    }, [reload]),
  );

  return (
    <Screen refreshing={refreshing} onRefresh={() => reload(true)}>
      <Row style={{ justifyContent: 'space-between', paddingTop: 8 }}>
        <View style={{ flex: 1 }}>
          <Txt v="h1">Community</Txt>
          <Txt color={colors.muted}>Free neighbor help, giveaways, swaps &amp; borrowing — never uses home credits.</Txt>
        </View>
        <Button small icon="add" title="Post" onPress={() => router.push('/community/new')} />
      </Row>

      <Row gap={8} style={{ flexWrap: 'wrap' }}>
        <Chip label="Trusted Circles" icon="people-circle-outline" tone="mint" onPress={() => router.push('/circles')} />
        <Chip label="Swap Matches" icon="git-network-outline" tone="mint" onPress={() => router.push('/matches')} />
        <Chip label="My Activity" icon="pulse-outline" tone="mint" onPress={() => router.push('/swaps')} />
      </Row>

      <Card style={{ gap: 10 }}>
        <SearchBar value={q} onChangeText={setQ} placeholder="Search sofa, drill, ladder, moving..." />
        <Row gap={8}>
          <View style={{ flex: 2 }}>
            <Field label="City" value={city} onChangeText={setCity} placeholder="Charlotte" />
          </View>
          <View style={{ flex: 1 }}>
            <Field label="ZIP" value={zip} onChangeText={setZip} placeholder="28203" keyboardType="number-pad" />
          </View>
        </Row>
        <ScrollView horizontal showsHorizontalScrollIndicator={false}>
          <Row gap={8}>
            {TYPES.map((t) => (
              <Chip
                key={t.label}
                label={t.label}
                selected={listingType === t.value}
                onPress={() => setListingType(t.value)}
              />
            ))}
          </Row>
        </ScrollView>
      </Card>

      <ErrorNote text={error} />
      {error ? <Button small variant="ghost" title="Retry" onPress={reload} /> : null}

      {!refreshing && (!data || data.length === 0) ? (
        <Empty
          icon="heart-outline"
          title="No community posts match"
          body="Try another ZIP or post a free help request, giveaway, swap, or tool to lend.">
          <Button title="Create free post" onPress={() => router.push('/community/new')} />
        </Empty>
      ) : (
        (data ?? []).map((item) => (
          <Card key={item.id} onPress={() => router.push(`/community/${item.id}`)} style={{ gap: 8 }}>
            <Row style={{ justifyContent: 'space-between' }}>
              <CategoryBadge category={item.listing_type as CategoryKey} />
              <Txt v="caption" color={colors.muted} style={{ textTransform: 'none' }}>
                {item.neighborhood ? `${item.neighborhood} · ` : ''}
                {item.city} {item.zip_code}
              </Txt>
            </Row>
            <Txt v="h3">{item.title}</Txt>
            <Txt color={colors.muted} numberOfLines={2}>
              {item.description}
            </Txt>
            <Row style={{ justifyContent: 'space-between', marginTop: 4 }}>
              <Txt v="caption" color={colors.muted} style={{ textTransform: 'none' }}>
                Posted by {item.owner.name}
              </Txt>
              <Txt v="caption" color={colors.violet} style={{ textTransform: 'none' }}>
                {item.help_capacity > 1
                  ? `${item.accepted_count}/${item.help_capacity} helpers matched`
                  : 'Free · 0 credits'}
              </Txt>
            </Row>
          </Card>
        ))
      )}
    </Screen>
  );
}
