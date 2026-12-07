import Ionicons from '@expo/vector-icons/Ionicons';
import { Image } from 'expo-image';
import { LinearGradient } from 'expo-linear-gradient';
import { router } from 'expo-router';
import { StyleSheet, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';

import { Button, Row, Txt, type IconName } from '@/components/ui';
import { colors } from '@/lib/theme';

const HERO = 'https://images.unsplash.com/photo-1600585154340-be6161a56a0c?w=1200&q=80';

const POINTS: { icon: IconName; text: string }[] = [
  { icon: 'home-outline', text: 'List your home for the days you are away' },
  { icon: 'sparkles-outline', text: 'Earn credits when members stay with you' },
  { icon: 'airplane-outline', text: 'Spend them on a free stay anywhere' },
];

export default function Welcome() {
  return (
    <View style={{ flex: 1, backgroundColor: colors.tealDark }}>
      <Image source={{ uri: HERO }} style={StyleSheet.absoluteFill} contentFit="cover" />
      <LinearGradient colors={['rgba(7,58,51,0.2)', 'rgba(7,58,51,0.55)', 'rgba(7,58,51,0.97)']} style={StyleSheet.absoluteFill} />
      <SafeAreaView style={styles.inner}>
        <Row gap={10}>
          <View style={styles.logo}>
            <Ionicons name="swap-horizontal" size={22} color={colors.white} />
          </View>
          <Txt v="h2" color={colors.white}>
            SwapNest
          </Txt>
        </Row>
        <View style={{ gap: 22 }}>
          <Txt v="display" color={colors.white} style={{ fontSize: 38, lineHeight: 44 }}>
            Your home is free while you travel. So is theirs.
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
            <Button title="Get started" icon="arrow-forward" onPress={() => router.push('/signup')} />
            <Button title="I already have an account" variant="outline" onPress={() => router.push('/login')} />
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
