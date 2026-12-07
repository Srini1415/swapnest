import Ionicons from '@expo/vector-icons/Ionicons';
import { useLocalSearchParams } from 'expo-router';
import { View } from 'react-native';

import { BackHeader } from '@/components/BackHeader';
import { Card, Row, Screen, Txt, type IconName } from '@/components/ui';
import { POLICIES } from '@/lib/policies';
import { colors } from '@/lib/theme';

export default function Policies() {
  const { section } = useLocalSearchParams<{ section?: string }>();
  const sections = section
    ? [...POLICIES.filter((p) => p.id === section), ...POLICIES.filter((p) => p.id !== section)]
    : POLICIES;

  return (
    <Screen>
      <BackHeader title="Rules & policies" />
      <Txt color={colors.muted}>How SwapNest works and the rules every member agrees to.</Txt>
      {sections.map((p) => {
        const focused = p.id === section;
        return (
          <Card key={p.id} style={[{ gap: 10 }, focused && { borderWidth: 2, borderColor: colors.teal }]}>
            <Row gap={10}>
              <View style={{ width: 36, height: 36, borderRadius: 18, backgroundColor: colors.tealSoft, alignItems: 'center', justifyContent: 'center' }}>
                <Ionicons name={p.icon as IconName} size={18} color={colors.teal} />
              </View>
              <Txt v="h3" style={{ flex: 1 }}>
                {p.title}
              </Txt>
            </Row>
            {p.body.map((line, i) => (
              <Row key={i} gap={8} style={{ alignItems: 'flex-start' }}>
                <Txt color={colors.teal}>•</Txt>
                <Txt style={{ flex: 1 }}>{line}</Txt>
              </Row>
            ))}
          </Card>
        );
      })}
    </Screen>
  );
}
