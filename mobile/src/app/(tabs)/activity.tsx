import { useState } from 'react';
import { View } from 'react-native';

import { Chip, Empty, Row, Screen, Txt } from '@/components/ui';
import { colors } from '@/lib/theme';

export default function ActivityScreen() {
  const [tab, setTab] = useState<'posts' | 'offers'>('posts');

  return (
    <Screen>
      <View style={{ paddingTop: 8, gap: 6 }}>
        <Txt v="h1">My Activity</Txt>
        <Txt v="small" color={colors.muted}>
          Track your posts, incoming offers, scheduling, and completed exchanges.
        </Txt>
      </View>

      <Row gap={8}>
        <Chip label="My posts" selected={tab === 'posts'} onPress={() => setTab('posts')} />
        <Chip label="My offers" selected={tab === 'offers'} onPress={() => setTab('offers')} />
      </Row>

      <Empty
        icon="list-outline"
        title={tab === 'posts' ? 'No posts yet' : 'No offers yet'}
        body={
          tab === 'posts'
            ? 'Posts you create and their incoming offers will appear here in Task 2.'
            : 'Offers you send to neighbors and mutual completion confirmations will appear here in Task 2.'
        }
      />
    </Screen>
  );
}
