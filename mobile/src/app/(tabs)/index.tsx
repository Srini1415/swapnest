import { router } from 'expo-router';
import { useState } from 'react';
import { ScrollView, View } from 'react-native';

import { Button, Chip, Empty, Field, Row, Screen, Txt } from '@/components/ui';
import { useMe } from '@/lib/auth';
import { colors } from '@/lib/theme';
import { LISTING_TYPES, type ListingType } from '@/lib/types';

export default function ExploreScreen() {
  const me = useMe();
  const [query, setQuery] = useState('');
  const [selectedType, setSelectedType] = useState<ListingType | 'all'>('all');

  const areaLabel = [me.neighborhood, me.city].filter(Boolean).join(' · ') || 'Charlotte, NC';

  return (
    <Screen>
      <View style={{ paddingTop: 8, gap: 6 }}>
        <Row style={{ justifyContent: 'space-between' }}>
          <Txt v="h1">Explore nearby</Txt>
          <Chip label={areaLabel} icon="location-outline" tone="mint" />
        </Row>
        <Txt v="small" color={colors.muted}>
          Free local help, giveaways, swaps, and borrowing. Approximate area only.
        </Txt>
      </View>

      <Field
        value={query}
        onChangeText={setQuery}
        placeholder="Search help, tools, furniture, books..."
        accessibilityLabel="Search nearby listings"
      />

      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }}>
        <Chip label="All" selected={selectedType === 'all'} onPress={() => setSelectedType('all')} />
        {LISTING_TYPES.map((t) => (
          <Chip key={t.key} label={t.label} selected={selectedType === t.key} onPress={() => setSelectedType(t.key)} />
        ))}
      </ScrollView>

      <Empty
        icon="compass-outline"
        title="No nearby listings yet"
        body="Foundation is ready. Live local listings, search, and filters are being wired in Task 2.">
        <Button title="Post a listing" icon="add-circle-outline" small onPress={() => router.push('/post')} />
      </Empty>
    </Screen>
  );
}
