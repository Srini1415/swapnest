import Ionicons from '@expo/vector-icons/Ionicons';
import { useEffect, useState } from 'react';
import { View } from 'react-native';

import { BackHeader } from '@/components/BackHeader';
import { Card, Row, Screen, Section, Txt } from '@/components/ui';
import { api } from '@/lib/api';
import { FALLBACK_POLICIES } from '@/lib/policies';
import { colors } from '@/lib/theme';
import type { PoliciesResponse } from '@/lib/types';

export default function PoliciesScreen() {
  const [data, setData] = useState<PoliciesResponse>(FALLBACK_POLICIES);

  useEffect(() => {
    api
      .get<PoliciesResponse>('/policies')
      .then(setData)
      .catch(() => setData(FALLBACK_POLICIES));
  }, []);

  return (
    <Screen>
      <BackHeader title="Rules, Privacy & Support" />

      <Card style={{ backgroundColor: colors.redSoft, gap: 6 }}>
        <Row gap={8}>
          <Ionicons name="warning-outline" size={18} color={colors.red} />
          <Txt v="label" color={colors.red}>
            Not an emergency service
          </Txt>
        </Row>
        <Txt v="small" color={colors.ink}>
          {data.emergency_notice}
        </Txt>
      </Card>

      <Section title="Community principles">
        <Card style={{ gap: 10 }}>
          {data.principles.map((line) => (
            <Row key={line} gap={10} style={{ alignItems: 'flex-start' }}>
              <Ionicons name="checkmark-circle-outline" size={18} color={colors.teal} style={{ marginTop: 2 }} />
              <Txt v="small" style={{ flex: 1 }}>
                {line}
              </Txt>
            </Row>
          ))}
        </Card>
      </Section>

      <Section title="Prohibited items & activities">
        <Card style={{ gap: 10 }}>
          {data.prohibited.map((line) => (
            <Row key={line} gap={10} style={{ alignItems: 'flex-start' }}>
              <Ionicons name="close-circle-outline" size={18} color={colors.red} style={{ marginTop: 2 }} />
              <Txt v="small" style={{ flex: 1 }}>
                {line}
              </Txt>
            </Row>
          ))}
        </Card>
      </Section>

      <Section title="Account deletion & support">
        <Card style={{ gap: 8 }}>
          <Txt v="small">{data.account_deletion.summary}</Txt>
          <Txt v="small" color={colors.muted}>
            In app: {data.account_deletion.in_app}
          </Txt>
          <Txt v="small" color={colors.muted}>
            Support: {data.support_email}
          </Txt>
          <View style={{ paddingTop: 4 }}>
            <Txt v="caption" color={colors.faint}>
              Terms {data.terms_version} · Privacy {data.privacy_version} · {data.pilot_area}
            </Txt>
          </View>
        </Card>
      </Section>
    </Screen>
  );
}
