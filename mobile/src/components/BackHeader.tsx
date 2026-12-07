import { router } from 'expo-router';

import { IconCircle, Row, Txt } from './ui';

export function BackHeader({ title }: { title: string }) {
  return (
    <Row gap={12} style={{ paddingTop: 8 }}>
      <IconCircle name="chevron-back" onPress={() => (router.canGoBack() ? router.back() : router.replace('/'))} />
      <Txt v="h2" numberOfLines={1} style={{ flex: 1 }}>
        {title}
      </Txt>
    </Row>
  );
}
