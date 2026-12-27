import { View } from 'react-native';

import { Empty, Screen, Txt } from '@/components/ui';
import { colors } from '@/lib/theme';

export default function MessagesScreen() {
  return (
    <Screen>
      <View style={{ paddingTop: 8, gap: 6 }}>
        <Txt v="h1">Messages</Txt>
        <Txt v="small" color={colors.muted}>
          Private conversations bound to an active listing or offer — participants only.
        </Txt>
      </View>

      <Empty
        icon="chatbubbles-outline"
        title="No conversations yet"
        body="When you send or accept an offer, private messaging with report and block controls will appear here in Task 3."
      />
    </Screen>
  );
}
