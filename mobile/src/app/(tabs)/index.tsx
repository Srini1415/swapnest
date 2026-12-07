import Ionicons from '@expo/vector-icons/Ionicons';
import { LinearGradient } from 'expo-linear-gradient';
import { router } from 'expo-router';
import { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { HomeCard } from '@/components/HomeCard';
import { Avatar, Chip, Empty, ErrorNote, Loading, Row, Txt } from '@/components/ui';
import { useLoad } from '@/hooks/useLoad';
import { api, qs } from '@/lib/api';
import { useMe } from '@/lib/auth';
import { firstName } from '@/lib/format';
import { colors, fonts, shadow } from '@/lib/theme';
import type { Circle, SearchResult } from '@/lib/types';

const NIGHTS = [3, 5, 7, 10, 14];

export default function Explore() {
  const me = useMe();
  const insets = useSafeAreaInsets();
  const [query, setQuery] = useState('');
  const [city, setCity] = useState('');
  const [nights, setNights] = useState(5);
  const [circleId, setCircleId] = useState<number | null>(null);

  const cities = useLoad(() => api.get<string[]>('/cities'));
  const circles = useLoad(() => api.get<Circle[]>('/circles'));
  const results = useLoad(
    () => api.get<SearchResult[]>(`/search${qs({ city: city.split(',')[0], nights, circle_id: circleId })}`),
    [city, nights, circleId],
  );
  const myCircles = (circles.data ?? []).filter((c) => c.is_member);

  return (
    <ScrollView style={{ flex: 1, backgroundColor: colors.bg }} contentContainerStyle={{ paddingBottom: 120 }} keyboardShouldPersistTaps="handled">
      <LinearGradient colors={[colors.teal, colors.tealDark]} style={[styles.header, { paddingTop: insets.top + 16 }]}>
        <View style={styles.inner}>
          <Row style={{ justifyContent: 'space-between' }}>
            <View style={{ flex: 1 }}>
              <Txt v="small" color="rgba(255,255,255,0.75)">
                Hi {firstName(me.name)}, where to next?
              </Txt>
              <Txt v="h1" color={colors.white}>
                Find a home to swap
              </Txt>
            </View>
            <Pressable onPress={() => router.push('/credits')} style={styles.credits}>
              <Ionicons name="sparkles" size={15} color={colors.gold} />
              <Txt v="label" color={colors.white}>
                {me.credits}
              </Txt>
            </Pressable>
            <Pressable onPress={() => router.push('/profile')} style={{ marginLeft: 10 }}>
              <Avatar uri={me.avatar_url} size={42} ring />
            </Pressable>
          </Row>
          <View style={styles.search}>
            <Ionicons name="search" size={19} color={colors.muted} />
            <TextInput
              value={query}
              onChangeText={setQuery}
              onSubmitEditing={() => setCity(query.trim())}
              placeholder="Search a city, e.g. New York"
              placeholderTextColor={colors.faint}
              returnKeyType="search"
              style={styles.searchInput}
            />
            {!!query && (
              <Pressable
                accessibilityLabel="clear search"
                onPress={() => {
                  setQuery('');
                  setCity('');
                }}>
                <Ionicons name="close-circle" size={19} color={colors.faint} />
              </Pressable>
            )}
          </View>
          <View style={{ gap: 8 }}>
            <Txt v="caption" color="rgba(255,255,255,0.7)">
              How many nights · any dates in the next 6 months
            </Txt>
            <Row gap={8} style={{ flexWrap: 'wrap' }}>
              {NIGHTS.map((n) => (
                <Pressable key={n} onPress={() => setNights(n)} style={[styles.night, nights === n && styles.nightOn]}>
                  <Txt v="label" color={nights === n ? colors.teal : colors.white}>
                    {n} nights
                  </Txt>
                </Pressable>
              ))}
            </Row>
          </View>
        </View>
      </LinearGradient>

      <View style={[styles.inner, { paddingHorizontal: 20, gap: 18, marginTop: 20 }]}>
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }}>
          <Chip
            label="Everywhere"
            icon="globe-outline"
            selected={!city}
            onPress={() => {
              setCity('');
              setQuery('');
            }}
          />
          {(cities.data ?? []).map((c) => (
            <Chip
              key={c}
              label={c.split(',')[0]}
              selected={city === c}
              onPress={() => {
                setCity(c);
                setQuery(c.split(',')[0]);
              }}
            />
          ))}
        </ScrollView>
        {myCircles.length > 0 && (
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }}>
            <Chip label="All members" icon="people-outline" tone="mint" selected={circleId === null} onPress={() => setCircleId(null)} />
            {myCircles.map((c) => (
              <Chip key={c.id} label={c.name} icon={c.private ? 'lock-closed-outline' : 'people-outline'} tone="mint" selected={circleId === c.id} onPress={() => setCircleId(c.id)} />
            ))}
          </ScrollView>
        )}

        <View>
          <Txt v="h2">{city ? `Open in ${city.split(',')[0]}` : 'Open right now'}</Txt>
          <Txt v="small" color={colors.muted}>
            Flexible dates: we show the first {nights}-night stay that fits each home.
          </Txt>
        </View>

        <ErrorNote text={results.error} />
        {!results.data && !results.error ? (
          <Loading />
        ) : results.data?.length === 0 ? (
          <Empty icon="search-outline" title="No open homes match yet" body="Try fewer nights, another city, or add it to your Matches so we can find you a chain.">
            <Chip label="Add a trip wish" icon="add" tone="mint" onPress={() => router.push('/matches')} />
          </Empty>
        ) : (
          results.data?.map((r) => (
            <HomeCard
              key={r.home.id}
              home={r.home}
              start={r.start}
              end={r.end}
              nights={r.nights}
              total={r.total_credits}
              onPress={() => router.push({ pathname: '/home/[id]', params: { id: r.home.id, nights: r.nights, start: r.start } })}
            />
          ))
        )}
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  header: { paddingHorizontal: 20, paddingBottom: 24, borderBottomLeftRadius: 32, borderBottomRightRadius: 32 },
  inner: { width: '100%', maxWidth: 760, alignSelf: 'center', gap: 18 },
  credits: { flexDirection: 'row', alignItems: 'center', gap: 5, backgroundColor: 'rgba(255,255,255,0.14)', paddingHorizontal: 12, paddingVertical: 8, borderRadius: 999 },
  search: { flexDirection: 'row', alignItems: 'center', gap: 10, backgroundColor: colors.card, borderRadius: 999, paddingHorizontal: 18, height: 54, ...shadow },
  searchInput: { flex: 1, fontFamily: fonts.medium, fontSize: 15, color: colors.ink, height: '100%' },
  night: { paddingHorizontal: 14, paddingVertical: 8, borderRadius: 999, borderWidth: 1, borderColor: 'rgba(255,255,255,0.35)' },
  nightOn: { backgroundColor: colors.white, borderColor: colors.white },
});
