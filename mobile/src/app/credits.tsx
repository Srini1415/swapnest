import { router } from 'expo-router';
import { Pressable, View } from 'react-native';

import { BackHeader } from '@/components/BackHeader';
import { Card, Empty, ErrorNote, Loading, Screen, Section, Txt } from '@/components/ui';
import { useLoad } from '@/hooks/useLoad';
import { api } from '@/lib/api';
import { shortDate } from '@/lib/format';
import { colors } from '@/lib/theme';
import type { CreditTxn } from '@/lib/types';

const HOW = [
  'Host a member in your home to earn credits for every night they stay.',
  'Spend credits to stay in any member’s home, no direct trade needed.',
  'New members start with 300 credits.',
  'Credits are held when a host accepts your request and released to them after checkout.',
  'Cancellations are refunded per the cancellation policy.',
];

export default function Credits() {
  const { data, error, reload, refreshing } = useLoad(() => api.get<{ balance: number; transactions: CreditTxn[] }>('/me/credits'));

  return (
    <Screen refreshing={refreshing} onRefresh={() => reload(true)}>
      <BackHeader title="Credits" />
      <ErrorNote text={error} />
      {!data ? (
        <Loading />
      ) : (
        <>
          <Card style={{ backgroundColor: colors.teal, gap: 4 }}>
            <Txt v="caption" color={colors.tealSoft}>
              Balance
            </Txt>
            <Txt v="display" color={colors.white}>
              {data.balance} credits
            </Txt>
          </Card>
          <Card style={{ gap: 8 }}>
            <Txt v="h3">How credits work</Txt>
            {HOW.map((line) => (
              <Txt key={line} v="small" color={colors.muted}>
                • {line}
              </Txt>
            ))}
          </Card>
          <Section title="History">
            {data.transactions.length === 0 ? (
              <Empty icon="wallet-outline" title="No transactions yet" body="Host or book a swap to see credits move here." />
            ) : (
              <Card style={{ gap: 0, paddingVertical: 4 }}>
                {data.transactions.map((t, i) => (
                  <Pressable
                    key={t.id}
                    disabled={!t.swap_id}
                    onPress={() => t.swap_id && router.push({ pathname: '/swap/[id]', params: { id: t.swap_id } })}
                    style={{ flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 12, borderTopWidth: i ? 1 : 0, borderTopColor: colors.line }}>
                    <View style={{ flex: 1 }}>
                      <Txt v="medium">{t.reason}</Txt>
                      <Txt v="small" color={colors.muted}>
                        {shortDate(t.created_at.slice(0, 10))}
                        {t.swap_id ? ' · View swap' : ''}
                      </Txt>
                    </View>
                    <Txt v="h3" color={t.amount >= 0 ? colors.teal : colors.red}>
                      {t.amount >= 0 ? '+' : ''}
                      {t.amount}
                    </Txt>
                  </Pressable>
                ))}
              </Card>
            )}
          </Section>
        </>
      )}
    </Screen>
  );
}
