import Ionicons from '@expo/vector-icons/Ionicons';
import { useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import { addDays, monthLabel, parseDate, toIso, today } from '@/lib/format';
import { colors } from '@/lib/theme';

import { Row, Txt } from './ui';

const WEEK = ['S', 'M', 'T', 'W', 'T', 'F', 'S'];

export function RangePicker({
  start,
  end,
  onChange,
}: {
  start: string | null;
  end: string | null;
  onChange: (start: string | null, end: string | null) => void;
}) {
  const first = start ? parseDate(start) : today();
  const [month, setMonth] = useState(new Date(first.getFullYear(), first.getMonth(), 1));
  const min = today();

  const days: (Date | null)[] = [];
  for (let i = 0; i < month.getDay(); i++) days.push(null);
  const count = new Date(month.getFullYear(), month.getMonth() + 1, 0).getDate();
  for (let d = 1; d <= count; d++) days.push(new Date(month.getFullYear(), month.getMonth(), d));

  const pick = (d: Date) => {
    const iso = toIso(d);
    if (!start || end || iso <= start) onChange(iso, null);
    else onChange(start, iso);
  };

  const canPrev = month > new Date(min.getFullYear(), min.getMonth(), 1);

  return (
    <View style={{ gap: 10 }}>
      <Row style={{ justifyContent: 'space-between' }}>
        <Pressable
          accessibilityLabel="previous month"
          disabled={!canPrev}
          onPress={() => setMonth(new Date(month.getFullYear(), month.getMonth() - 1, 1))}
          style={[styles.nav, !canPrev && { opacity: 0.3 }]}>
          <Ionicons name="chevron-back" size={18} color={colors.teal} />
        </Pressable>
        <Txt v="h3">{monthLabel(month)}</Txt>
        <Pressable accessibilityLabel="next month" onPress={() => setMonth(new Date(month.getFullYear(), month.getMonth() + 1, 1))} style={styles.nav}>
          <Ionicons name="chevron-forward" size={18} color={colors.teal} />
        </Pressable>
      </Row>
      <View style={styles.grid}>
        {WEEK.map((w, i) => (
          <View key={`w${i}`} style={styles.cell}>
            <Txt v="caption" color={colors.faint}>
              {w}
            </Txt>
          </View>
        ))}
        {days.map((d, i) => {
          if (!d) return <View key={`e${i}`} style={styles.cell} />;
          const iso = toIso(d);
          const past = d < min;
          const edge = iso === start || iso === end;
          const inside = !!start && !!end && iso > start && iso < end;
          return (
            <Pressable key={iso} disabled={past} onPress={() => pick(d)} style={styles.cell} accessibilityLabel={iso}>
              <View style={[styles.day, inside && styles.inside, edge && styles.edge]}>
                <Txt v="label" color={edge ? colors.white : past ? colors.line : colors.ink}>
                  {d.getDate()}
                </Txt>
              </View>
            </Pressable>
          );
        })}
      </View>
      <Txt v="small" color={colors.muted} center>
        {!start ? 'Tap the first day' : !end ? 'Now tap the last day' : 'Tap any day to start over'}
      </Txt>
    </View>
  );
}

export function defaultWindow(nights = 7, offset = 21): [string, string] {
  const s = addDays(today(), offset);
  return [toIso(s), toIso(addDays(s, nights))];
}

const styles = StyleSheet.create({
  nav: { width: 36, height: 36, borderRadius: 18, backgroundColor: colors.tealSoft, alignItems: 'center', justifyContent: 'center' },
  grid: { flexDirection: 'row', flexWrap: 'wrap' },
  cell: { width: `${100 / 7}%`, aspectRatio: 1, alignItems: 'center', justifyContent: 'center', maxHeight: 48 },
  day: { width: '86%', height: '86%', maxWidth: 40, maxHeight: 40, borderRadius: 999, alignItems: 'center', justifyContent: 'center' },
  inside: { backgroundColor: colors.tealSoft, borderRadius: 8 },
  edge: { backgroundColor: colors.teal },
});
