import Ionicons from '@expo/vector-icons/Ionicons';
import { LinearGradient } from 'expo-linear-gradient';
import { router } from 'expo-router';
import { StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { Button, Chip, Row, Txt, type IconName } from '@/components/ui';
import { colors } from '@/lib/theme';

const POINTS: { icon: IconName; text: string }[] = [
  { icon: 'hand-left-outline', text: 'Ask for or offer practical neighborhood help' },
  { icon: 'gift-outline', text: 'Give items away, swap, or borrow household goods' },
  { icon: 'shield-checkmark-outline', text: 'Free, no payments, consent-based trust signals' },
];

export default function Welcome() {
  return (
    <View style={{ flex: 1, backgroundColor: colors.tealDark }}>
      <LinearGradient colors={[colors.teal, colors.tealDark, '#042621']} style={StyleSheet.absoluteFill} />
      <SafeAreaView style={styles.inner}>
        <Row gap={10} style={{ justifyContent: 'space-between' }}>
          <Row gap={10}>
            <View style={styles.logo}>
              <Ionicons name="swap-horizontal" size={22} color={colors.white} />
            </View>
            <Txt v="h2" color={colors.white}>
              SwapNest
            </Txt>
          </Row>
          <Chip label="Charlotte Pilot" tone="white" />
        </Row>
        <View style={{ gap: 22 }}>
          <Txt v="display" color={colors.white} style={{ fontSize: 36, lineHeight: 42 }}>
            Share, exchange and help locally.
          </Txt>
          <View style={{ gap: 12 }}>
            {POINTS.map((p) => (
              <Row key={p.text} gap={12}>
                <View style={styles.point}>
                  <Ionicons name={p.icon} size={18} color={colors.white} />
                </View>
                <Txt v="medium" color="rgba(255,255,255,0.92)" style={{ flex: 1 }}>
                  {p.text}
                </Txt>
              </Row>
            ))}
          </View>
          <View style={{ gap: 10, marginTop: 6 }}>
            <Button title="Create account" icon="arrow-forward" onPress={() => router.push('/signup')} />
            <Button title="Sign in" variant="outline" onPress={() => router.push('/login')} />
          </View>
        </View>
      </SafeAreaView>
    </View>
  );
}

const styles = StyleSheet.create({
  inner: { flex: 1, justifyContent: 'space-between', padding: 24, width: '100%', maxWidth: 560, alignSelf: 'center' },
  logo: { width: 40, height: 40, borderRadius: 12, backgroundColor: colors.orange, alignItems: 'center', justifyContent: 'center' },
  point: { width: 36, height: 36, borderRadius: 18, backgroundColor: 'rgba(255,255,255,0.16)', alignItems: 'center', justifyContent: 'center' },
});
