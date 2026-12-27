import Ionicons from '@expo/vector-icons/Ionicons';
import { Image } from 'expo-image';
import { LinearGradient } from 'expo-linear-gradient';
import { Pressable, StyleSheet, View } from 'react-native';

import { fmtRange, plural } from '@/lib/format';
import { colors, radius, shadow } from '@/lib/theme';
import type { HomeBrief } from '@/lib/types';

import { Avatar, Chip, Row, Txt } from './ui';

export function HomeCard({
  home,
  start,
  end,
  nights,
  total,
  onPress,
}: {
  home: HomeBrief;
  start?: string;
  end?: string;
  nights?: number;
  total?: number;
  onPress: () => void;
}) {
  return (
    <Pressable onPress={onPress} accessibilityRole="button" style={({ pressed }) => [styles.card, pressed && { transform: [{ scale: 0.99 }] }]}>
      <View style={styles.photoWrap}>
        <Image source={home.photo ? { uri: home.photo } : undefined} style={StyleSheet.absoluteFill} contentFit="cover" transition={250} />
        <LinearGradient colors={['rgba(0,0,0,0.05)', 'rgba(0,0,0,0)', 'rgba(0,0,0,0.65)']} style={StyleSheet.absoluteFill} />
        <Row style={styles.topRow}>
          <Chip tone="white" icon="location" label={home.city} />
          <Row gap={6}>
            {home.car_included && <Chip tone="white" icon="car-sport" label="Car" />}
            {home.pet_care && <Chip tone="white" icon="paw" label="Pet sit" />}
          </Row>
        </Row>
        <View style={styles.bottom}>
          <Txt v="h2" color={colors.white} numberOfLines={1}>
            {home.title}
          </Txt>
          <Row gap={8}>
            <Avatar uri={home.owner.avatar_url} size={24} ring />
            <Txt v="label" color={colors.white}>
              {home.owner.name}
            </Txt>
            {home.owner.verified && <Ionicons name="checkmark-circle" size={15} color="#7FE0C3" />}
            {home.rating !== null && (
              <Row gap={3}>
                <Ionicons name="star" size={13} color={colors.gold} />
                <Txt v="label" color={colors.white}>
                  {home.rating.toFixed(1)} ({home.review_count})
                </Txt>
              </Row>
            )}
          </Row>
        </View>
      </View>
      <View style={styles.info}>
        <Row gap={14}>
          <Spec icon="bed-outline" text={plural(home.bedrooms, 'bed')} />
          <Spec icon="water-outline" text={plural(home.bathrooms, 'bath')} />
          <Spec icon="people-outline" text={`Sleeps ${home.sleeps}`} />
        </Row>
        <View style={styles.divider} />
        <Row style={{ justifyContent: 'space-between' }}>
          <View>
            {start && end ? (
              <>
                <Txt v="h3">{fmtRange(start, end)}</Txt>
                <Txt v="small" color={colors.muted}>
                  {plural(nights ?? 0, 'night')} open
                </Txt>
              </>
            ) : (
              <Txt v="small" color={colors.muted}>
                {home.credits_per_night} credits / night
              </Txt>
            )}
          </View>
          {total !== undefined && (
            <View style={{ alignItems: 'flex-end' }}>
              <Row gap={4}>
                <Ionicons name="sparkles" size={14} color={colors.orange} />
                <Txt v="h2" color={colors.orange}>
                  {total}
                </Txt>
              </Row>
              <Txt v="small" color={colors.muted}>
                credits total
              </Txt>
            </View>
          )}
        </Row>
      </View>
    </Pressable>
  );
}

function Spec({ icon, text }: { icon: 'bed-outline' | 'water-outline' | 'people-outline'; text: string }) {
  return (
    <Row gap={5}>
      <Ionicons name={icon} size={15} color={colors.muted} />
      <Txt v="small" color={colors.muted}>
        {text}
      </Txt>
    </Row>
  );
}

const styles = StyleSheet.create({
  card: { backgroundColor: colors.card, borderRadius: radius.xl, overflow: 'hidden', ...shadow },
  photoWrap: { height: 230, backgroundColor: colors.tealSoft, justifyContent: 'space-between' },
  topRow: { justifyContent: 'space-between', padding: 14 },
  bottom: { padding: 16, gap: 8 },
  info: { padding: 16, gap: 12 },
  divider: { height: 1, backgroundColor: colors.line },
});
