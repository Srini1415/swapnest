import Ionicons from '@expo/vector-icons/Ionicons';
import { LinearGradient } from 'expo-linear-gradient';
import { router } from 'expo-router';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { NeighborhoodIllustration, SwapNestLogo } from '@/components/Brand';
import { Button, Row, Txt, type IconName } from '@/components/ui';
import { colors, fonts, gradients, radius, spacing } from '@/lib/theme';

const POINTS: { icon: IconName; bg: string; fg: string; text: string }[] = [
  { icon: 'gift-outline', bg: colors.giveawayBg, fg: colors.giveawayFg, text: 'Share free items, borrow tools & lend a hand nearby' },
  { icon: 'home-outline', bg: colors.homeBg, fg: colors.homeFg, text: 'Swap homes and earn credits when members stay with you' },
  { icon: 'shield-checkmark-outline', bg: colors.helpOfferBg, fg: colors.helpOfferFg, text: 'Private exact addresses, participant-only chat & safety controls' },
];

export default function Welcome() {
  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: colors.bg }}>
      <ScrollView contentContainerStyle={styles.inner}>
        <SwapNestLogo />

        <LinearGradient
          colors={gradients.heroPeach}
          start={{ x: 0, y: 0 }}
          end={{ x: 1, y: 1 }}
          style={styles.heroCard}>
          <View style={{ gap: 10 }}>
            <Text style={styles.heroHeadline}>
              Good things happen <Text style={{ color: colors.violet }}>nearby.</Text>
            </Text>
            <Txt color={colors.ink} style={{ opacity: 0.82 }}>
              Discover free neighbor help, giveaways, local swaps, and trusted home exchanges in one place.
            </Txt>
          </View>
          <View style={{ alignItems: 'center', marginTop: 6 }}>
            <NeighborhoodIllustration />
          </View>
        </LinearGradient>

        <View style={{ gap: 12 }}>
          {POINTS.map((p) => (
            <Row key={p.text} gap={12}>
              <View style={[styles.point, { backgroundColor: p.bg }]}>
                <Ionicons name={p.icon} size={18} color={p.fg} />
              </View>
              <Txt v="medium" style={{ flex: 1 }}>
                {p.text}
              </Txt>
            </Row>
          ))}
        </View>

        <View style={{ gap: 10, marginTop: 8 }}>
          <Button title="Get started" icon="arrow-forward" onPress={() => router.push('/signup')} />
          <Button title="I already have an account" variant="outline" onPress={() => router.push('/login')} />
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  inner: {
    flexGrow: 1,
    justifyContent: 'space-between',
    padding: spacing.xl,
    gap: spacing.xl,
    width: '100%',
    maxWidth: 560,
    alignSelf: 'center',
  },
  heroCard: {
    backgroundColor: colors.peach,
    borderRadius: radius.xl,
    padding: spacing.xl,
    gap: spacing.lg,
  },
  heroHeadline: {
    fontFamily: fonts.extrabold,
    fontSize: 34,
    lineHeight: 40,
    letterSpacing: -0.7,
    color: colors.ink,
  },
  point: { width: 38, height: 38, borderRadius: 19, alignItems: 'center', justifyContent: 'center' },
});
