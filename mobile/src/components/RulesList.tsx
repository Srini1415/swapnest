import Ionicons from '@expo/vector-icons/Ionicons';
import { View } from 'react-native';

import { colors, radius } from '@/lib/theme';
import type { HouseRules } from '@/lib/types';

import { Row, Txt, type IconName } from './ui';

export function RulesList({ rules, note }: { rules: HouseRules; note?: string }) {
  const items: { icon: IconName; text: string; ok: boolean }[] = [
    { icon: 'ban-outline', text: rules.smoking ? 'Smoking allowed' : 'No smoking', ok: rules.smoking },
    { icon: 'paw-outline', text: rules.pets ? 'Pets welcome' : 'No pets', ok: rules.pets },
    { icon: 'musical-notes-outline', text: rules.parties ? 'Small gatherings OK' : 'No parties or events', ok: rules.parties },
    { icon: 'happy-outline', text: rules.children ? 'Kids welcome' : 'Not suitable for kids', ok: rules.children },
    { icon: 'moon-outline', text: `Quiet hours ${rules.quiet_hours}`, ok: true },
  ];
  if (rules.max_guests) items.push({ icon: 'people-outline', text: `Max ${rules.max_guests} guests`, ok: true });
  return (
    <View style={{ gap: 10 }}>
      {items.map((it) => (
        <Row key={it.text} gap={10}>
          <Ionicons name={it.icon} size={18} color={it.ok ? colors.teal : colors.red} />
          <Txt v="medium">{it.text}</Txt>
        </Row>
      ))}
      {!!note && (
        <View style={{ backgroundColor: colors.goldSoft, padding: 12, borderRadius: radius.md }}>
          <Txt v="small" color="#7A5210">
            “{note}”
          </Txt>
        </View>
      )}
    </View>
  );
}
