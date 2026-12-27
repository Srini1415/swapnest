import Ionicons from '@expo/vector-icons/Ionicons';
import { router } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { Button, Card, Chip, Row, Screen, Section, Txt } from '@/components/ui';
import { colors } from '@/lib/theme';
import { LISTING_TYPES, type ListingType } from '@/lib/types';

export default function PostScreen() {
  const [chosen, setChosen] = useState<ListingType>('help_request');

  return (
    <Screen>
      <View style={{ paddingTop: 8, gap: 6 }}>
        <Row style={{ justifyContent: 'space-between' }}>
          <Txt v="h1">Post locally</Txt>
          <Chip label="Free · No money" tone="mint" />
        </Row>
        <Txt v="small" color={colors.muted}>
          Choose what you want to share or ask neighbors for in Charlotte.
        </Txt>
      </View>

      <Section title="Listing type">
        <View style={{ gap: 10 }}>
          {LISTING_TYPES.map((item) => {
            const active = chosen === item.key;
            return (
              <Card
                key={item.key}
                onPress={() => setChosen(item.key)}
                style={{
                  borderWidth: 1.5,
                  borderColor: active ? colors.teal : colors.line,
                  gap: 4,
                }}>
                <Row style={{ justifyContent: 'space-between' }}>
                  <Txt v="h3" color={active ? colors.teal : colors.ink}>
                    {item.label}
                  </Txt>
                  {active && <Ionicons name="checkmark-circle" size={20} color={colors.teal} />}
                </Row>
                <Txt v="small" color={colors.muted}>
                  Example: {item.example}
                </Txt>
              </Card>
            );
          })}
        </View>
      </Section>

      <Card style={{ backgroundColor: colors.goldSoft, gap: 6 }}>
        <Row gap={8}>
          <Ionicons name="shield-outline" size={18} color="#9A6514" />
          <Txt v="label" color="#9A6514">
            Safety reminder
          </Txt>
        </Row>
        <Txt v="small" color={colors.ink}>
          No payments, vehicles, rides, childcare, or dangerous equipment. Share only your approximate neighborhood publicly.
        </Txt>
        <Button title="Read prohibited items" variant="ghost" small onPress={() => router.push('/policies')} style={{ alignSelf: 'flex-start', paddingHorizontal: 0 }} />
      </Card>

      <Card style={{ gap: 6 }}>
        <Txt v="label" color={colors.teal}>
          Coming next (Task 2)
        </Txt>
        <Txt v="small" color={colors.muted}>
          Full create/edit form for {LISTING_TYPES.find((t) => t.key === chosen)?.label.toLowerCase()} with schedule, capacity, photos, and expiry.
        </Txt>
      </Card>
    </Screen>
  );
}
