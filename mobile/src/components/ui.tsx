import Ionicons from '@expo/vector-icons/Ionicons';
import { Image } from 'expo-image';
import { LinearGradient } from 'expo-linear-gradient';
import { useEffect, useState, type ComponentProps, type ReactNode } from 'react';
import {
  ActivityIndicator,
  Animated,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Switch,
  Text,
  TextInput,
  View,
  type StyleProp,
  type TextInputProps,
  type TextStyle,
  type ViewStyle,
} from 'react-native';
import { SafeAreaView, type Edge } from 'react-native-safe-area-context';

import { colors, fonts, gradients, radius, shadow } from '@/lib/theme';

export type IconName = ComponentProps<typeof Ionicons>['name'];

const variants = {
  display: { fontFamily: fonts.extrabold, fontSize: 30, lineHeight: 36, letterSpacing: -0.6 },
  h1: { fontFamily: fonts.extrabold, fontSize: 26, lineHeight: 32, letterSpacing: -0.4 },
  h2: { fontFamily: fonts.bold, fontSize: 20, lineHeight: 26, letterSpacing: -0.2 },
  h3: { fontFamily: fonts.bold, fontSize: 16, lineHeight: 22 },
  body: { fontFamily: fonts.regular, fontSize: 15, lineHeight: 22 },
  medium: { fontFamily: fonts.medium, fontSize: 15, lineHeight: 22 },
  small: { fontFamily: fonts.medium, fontSize: 13, lineHeight: 18 },
  label: { fontFamily: fonts.semibold, fontSize: 13, lineHeight: 18 },
  caption: { fontFamily: fonts.semibold, fontSize: 11, lineHeight: 14, letterSpacing: 0.6, textTransform: 'uppercase' },
} satisfies Record<string, TextStyle>;

export function Txt({
  v = 'body',
  color = colors.ink,
  style,
  children,
  numberOfLines,
  center,
}: {
  v?: keyof typeof variants;
  color?: string;
  style?: StyleProp<TextStyle>;
  children: ReactNode;
  numberOfLines?: number;
  center?: boolean;
}) {
  return (
    <Text numberOfLines={numberOfLines} style={[variants[v], { color }, center && { textAlign: 'center' }, style]}>
      {children}
    </Text>
  );
}

type ButtonVariant = 'primary' | 'dark' | 'outline' | 'ghost' | 'danger' | 'light';

const buttonColors: Record<ButtonVariant, { bg: string; fg: string; border?: string }> = {
  primary: { bg: colors.orange, fg: colors.white },
  dark: { bg: colors.teal, fg: colors.white },
  outline: { bg: colors.card, fg: colors.ink, border: colors.line },
  ghost: { bg: 'transparent', fg: colors.teal },
  danger: { bg: colors.redSoft, fg: colors.red },
  light: { bg: colors.tealSoft, fg: colors.teal },
};

export function Button({
  title,
  onPress,
  variant = 'primary',
  icon,
  loading,
  disabled,
  small,
  style,
}: {
  title: string;
  onPress?: () => void;
  variant?: ButtonVariant;
  icon?: IconName;
  loading?: boolean;
  disabled?: boolean;
  small?: boolean;
  style?: StyleProp<ViewStyle>;
}) {
  const c = buttonColors[variant];
  const off = disabled || loading;
  const content = loading ? (
    <ActivityIndicator color={c.fg} />
  ) : (
    <>
      {icon && <Ionicons name={icon} size={small ? 16 : 18} color={c.fg} />}
      <Txt v={small ? 'label' : 'h3'} color={c.fg}>
        {title}
      </Txt>
    </>
  );

  if (variant === 'primary') {
    return (
      <Pressable
        accessibilityRole="button"
        onPress={off ? undefined : onPress}
        style={(state) => {
          const hovered = (state as { hovered?: boolean }).hovered;
          return [
            styles.buttonGradientOuter,
            !off && styles.buttonGlow,
            {
              opacity: off ? 0.5 : 1,
              transform: [{ scale: off ? 1 : state.pressed ? 0.97 : hovered ? 1.015 : 1 }],
            },
            style,
          ];
        }}>
        <LinearGradient
          colors={gradients.violetCta}
          start={{ x: 0, y: 0 }}
          end={{ x: 1, y: 1 }}
          style={[styles.button, small && styles.buttonSmall, { borderWidth: 0 }]}>
          {content}
        </LinearGradient>
      </Pressable>
    );
  }

  return (
    <Pressable
      accessibilityRole="button"
      onPress={off ? undefined : onPress}
      style={(state) => {
        const hovered = (state as { hovered?: boolean }).hovered;
        return [
          styles.button,
          small && styles.buttonSmall,
          {
            backgroundColor: hovered && variant === 'outline' ? colors.surface : c.bg,
            borderColor: hovered && variant === 'outline' ? colors.violet : (c.border ?? c.bg),
            opacity: off ? 0.5 : state.pressed ? 0.88 : 1,
            transform: [{ scale: off ? 1 : state.pressed ? 0.98 : 1 }],
          },
          style,
        ];
      }}>
      {content}
    </Pressable>
  );
}

export function Card({ children, style, onPress }: { children: ReactNode; style?: StyleProp<ViewStyle>; onPress?: () => void }) {
  if (onPress) {
    return (
      <Pressable
        onPress={onPress}
        style={(state) => {
          const hovered = (state as { hovered?: boolean }).hovered;
          return [
            styles.card,
            hovered && styles.cardHover,
            state.pressed && { opacity: 0.94, transform: [{ scale: 0.985 }] },
            style,
          ];
        }}>
        {children}
      </Pressable>
    );
  }
  return <View style={[styles.card, style]}>{children}</View>;
}

export function SkeletonGrid({ columns = 2, count = 4 }: { columns?: number; count?: number }) {
  const [pulse] = useState(() => new Animated.Value(0.45));

  useEffect(() => {
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(pulse, { toValue: 0.95, duration: 700, useNativeDriver: true }),
        Animated.timing(pulse, { toValue: 0.45, duration: 700, useNativeDriver: true }),
      ]),
    );
    loop.start();
    return () => loop.stop();
  }, [pulse]);

  return (
    <View style={styles.skelGrid} accessibilityLabel="Loading nearby listings">
      {Array.from({ length: count }).map((_, idx) => (
        <Animated.View
          key={idx}
          style={[
            styles.skelCard,
            { opacity: pulse, width: columns === 1 ? '100%' : `${Math.floor(100 / columns) - 2}%` },
          ]}>
          <View style={styles.skelThumb} />
          <View style={{ padding: 12, gap: 8 }}>
            <View style={[styles.skelLine, { width: '42%', height: 18, borderRadius: 99 }]} />
            <View style={[styles.skelLine, { width: '88%', height: 16 }]} />
            <View style={[styles.skelLine, { width: '65%', height: 12 }]} />
          </View>
        </Animated.View>
      ))}
    </View>
  );
}

type ChipTone = 'mint' | 'gold' | 'orange' | 'gray' | 'white' | 'red' | 'dark';

const chipColors: Record<ChipTone, { bg: string; fg: string }> = {
  mint: { bg: colors.tealSoft, fg: colors.teal },
  gold: { bg: colors.goldSoft, fg: '#9A6514' },
  orange: { bg: colors.orangeSoft, fg: colors.orange },
  gray: { bg: '#F1EDE6', fg: colors.muted },
  white: { bg: 'rgba(255,255,255,0.92)', fg: colors.ink },
  red: { bg: colors.redSoft, fg: colors.red },
  dark: { bg: colors.teal, fg: colors.white },
};

export function Chip({
  label,
  icon,
  tone = 'gray',
  selected,
  onPress,
  style,
}: {
  label: string;
  icon?: IconName;
  tone?: ChipTone;
  selected?: boolean;
  onPress?: () => void;
  style?: StyleProp<ViewStyle>;
}) {
  const c = chipColors[selected ? 'dark' : tone];
  const body = (
    <>
      {icon && <Ionicons name={icon} size={13} color={c.fg} />}
      <Txt v="label" color={c.fg}>
        {label}
      </Txt>
    </>
  );
  if (onPress) {
    return (
      <Pressable
        accessibilityRole="button"
        onPress={onPress}
        style={({ pressed }) => [styles.chip, { backgroundColor: c.bg, opacity: pressed ? 0.8 : 1 }, style]}>
        {body}
      </Pressable>
    );
  }
  return <View style={[styles.chip, { backgroundColor: c.bg }, style]}>{body}</View>;
}

export function Field({ label, hint, style, ...props }: TextInputProps & { label?: string; hint?: string }) {
  return (
    <View style={{ gap: 6 }}>
      {label && <Txt v="label">{label}</Txt>}
      <TextInput placeholderTextColor={colors.faint} style={[styles.input, props.multiline && styles.inputMulti, style]} {...props} />
      {hint && (
        <Txt v="small" color={colors.muted}>
          {hint}
        </Txt>
      )}
    </View>
  );
}

export function Avatar({ uri, size = 40, ring }: { uri?: string | null; size?: number; ring?: boolean }) {
  return (
    <Image
      source={uri ? { uri } : undefined}
      style={{
        width: size,
        height: size,
        borderRadius: size / 2,
        backgroundColor: colors.tealSoft,
        borderWidth: ring ? 2 : 0,
        borderColor: colors.white,
      }}
      contentFit="cover"
    />
  );
}

export function Screen({
  children,
  scroll = true,
  edges = ['top'],
  refreshing,
  onRefresh,
  padded = true,
  footer,
}: {
  children: ReactNode;
  scroll?: boolean;
  edges?: Edge[];
  refreshing?: boolean;
  onRefresh?: () => void;
  padded?: boolean;
  footer?: ReactNode;
}) {
  return (
    <SafeAreaView edges={edges} style={styles.screen}>
      {scroll ? (
        <ScrollView
          contentContainerStyle={[padded && styles.padded, styles.scrollInner]}
          keyboardShouldPersistTaps="handled"
          refreshControl={onRefresh ? <RefreshControl refreshing={!!refreshing} onRefresh={onRefresh} tintColor={colors.teal} /> : undefined}>
          {children}
        </ScrollView>
      ) : (
        <View style={[{ flex: 1 }, padded && styles.padded]}>{children}</View>
      )}
      {footer}
    </SafeAreaView>
  );
}

export function Row({ children, gap = 8, style }: { children: ReactNode; gap?: number; style?: StyleProp<ViewStyle> }) {
  return <View style={[{ flexDirection: 'row', alignItems: 'center', gap }, style]}>{children}</View>;
}

export function Section({ title, action, children }: { title: string; action?: ReactNode; children: ReactNode }) {
  return (
    <View style={{ gap: 12 }}>
      <Row style={{ justifyContent: 'space-between' }}>
        <Txt v="h2">{title}</Txt>
        {action}
      </Row>
      {children}
    </View>
  );
}

export function Empty({ icon, title, body, children }: { icon: IconName; title: string; body?: string; children?: ReactNode }) {
  return (
    <Card style={{ alignItems: 'center', gap: 10, paddingVertical: 28 }}>
      <View style={styles.emptyIcon}>
        <Ionicons name={icon} size={26} color={colors.teal} />
      </View>
      <Txt v="h3" center>
        {title}
      </Txt>
      {body && (
        <Txt v="small" color={colors.muted} center>
          {body}
        </Txt>
      )}
      {children}
    </Card>
  );
}

export function Loading() {
  return (
    <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', padding: 40, backgroundColor: colors.bg }}>
      <ActivityIndicator color={colors.teal} size="large" />
    </View>
  );
}

export function ErrorNote({ text }: { text: string | null }) {
  if (!text) return null;
  return (
    <View style={styles.error}>
      <Ionicons name="alert-circle" size={18} color={colors.red} />
      <Txt v="small" color={colors.red} style={{ flex: 1 }}>
        {text}
      </Txt>
    </View>
  );
}

export function Stepper({ value, onChange, min = 1, max = 60, suffix }: { value: number; onChange: (n: number) => void; min?: number; max?: number; suffix?: string }) {
  return (
    <Row gap={12}>
      <Pressable accessibilityLabel="decrease" onPress={() => onChange(Math.max(min, value - 1))} style={styles.stepBtn}>
        <Ionicons name="remove" size={18} color={colors.teal} />
      </Pressable>
      <Txt v="h3" style={{ minWidth: 70, textAlign: 'center' }}>
        {value} {suffix}
      </Txt>
      <Pressable accessibilityLabel="increase" onPress={() => onChange(Math.min(max, value + 1))} style={styles.stepBtn}>
        <Ionicons name="add" size={18} color={colors.teal} />
      </Pressable>
    </Row>
  );
}

export function Toggle({ label, sub, value, onChange, icon }: { label: string; sub?: string; value: boolean; onChange: (v: boolean) => void; icon?: IconName }) {
  return (
    <Row gap={12} style={{ paddingVertical: 6 }}>
      {icon && <Ionicons name={icon} size={20} color={colors.teal} />}
      <View style={{ flex: 1 }}>
        <Txt v="medium">{label}</Txt>
        {sub && (
          <Txt v="small" color={colors.muted}>
            {sub}
          </Txt>
        )}
      </View>
      <Switch value={value} onValueChange={onChange} trackColor={{ true: colors.teal, false: colors.line }} thumbColor={colors.white} />
    </Row>
  );
}

export function Check({ checked, onChange, children }: { checked: boolean; onChange: (v: boolean) => void; children: ReactNode }) {
  return (
    <Pressable accessibilityRole="checkbox" accessibilityState={{ checked }} onPress={() => onChange(!checked)} style={{ flexDirection: 'row', gap: 10, alignItems: 'flex-start' }}>
      <View style={[styles.checkbox, checked && { backgroundColor: colors.teal, borderColor: colors.teal }]}>
        {checked && <Ionicons name="checkmark" size={15} color={colors.white} />}
      </View>
      <View style={{ flex: 1 }}>{children}</View>
    </Pressable>
  );
}

export function Stars({ value, size = 14, onChange }: { value: number; size?: number; onChange?: (n: number) => void }) {
  return (
    <Row gap={onChange ? 8 : 2}>
      {[1, 2, 3, 4, 5].map((n) => (
        <Pressable key={n} disabled={!onChange} onPress={() => onChange?.(n)} accessibilityLabel={`${n} stars`}>
          <Ionicons name={n <= Math.round(value) ? 'star' : 'star-outline'} size={size} color={colors.gold} />
        </Pressable>
      ))}
    </Row>
  );
}

export function IconCircle({ name, onPress, light }: { name: IconName; onPress?: () => void; light?: boolean }) {
  return (
    <Pressable onPress={onPress} accessibilityRole="button" style={[styles.iconCircle, light && { backgroundColor: 'rgba(255,255,255,0.92)' }]}>
      <Ionicons name={name} size={20} color={colors.ink} />
    </Pressable>
  );
}

export function Divider() {
  return <View style={{ height: 1, backgroundColor: colors.line }} />;
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.bg },
  padded: { paddingHorizontal: 20 },
  scrollInner: { paddingBottom: 112, gap: 16, width: '100%', maxWidth: 1312, alignSelf: 'center' },
  button: {
    minHeight: 48,
    borderRadius: radius.pill,
    paddingHorizontal: 20,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
    borderWidth: 1,
  },
  buttonGradientOuter: { borderRadius: radius.pill, overflow: 'hidden' },
  buttonSmall: { minHeight: 38, paddingHorizontal: 14 },
  buttonGlow: { shadowColor: colors.violet, shadowOpacity: 0.28, shadowRadius: 12, shadowOffset: { width: 0, height: 5 }, elevation: 4 },
  card: { backgroundColor: colors.card, borderRadius: radius.lg, padding: 16, borderWidth: 1, borderColor: colors.line, ...shadow },
  cardHover: { borderColor: '#D6C5FA', shadowOpacity: 0.12, shadowRadius: 16 },
  skelGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: 12, paddingVertical: 8 },
  skelCard: { backgroundColor: colors.card, borderRadius: radius.lg, borderWidth: 1, borderColor: colors.line, overflow: 'hidden' },
  skelThumb: { width: '100%', aspectRatio: 4 / 3, backgroundColor: colors.surface },
  skelLine: { backgroundColor: colors.surface, borderRadius: 6 },
  chip: { flexDirection: 'row', alignItems: 'center', gap: 5, paddingHorizontal: 11, paddingVertical: 6, borderRadius: radius.pill, alignSelf: 'flex-start' },
  input: {
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.line,
    borderRadius: radius.md,
    paddingHorizontal: 16,
    paddingVertical: 14,
    fontFamily: fonts.medium,
    fontSize: 15,
    color: colors.ink,
  },
  inputMulti: { minHeight: 96, textAlignVertical: 'top' },
  emptyIcon: { width: 56, height: 56, borderRadius: 28, backgroundColor: colors.tealSoft, alignItems: 'center', justifyContent: 'center' },
  error: { flexDirection: 'row', gap: 8, alignItems: 'center', backgroundColor: colors.redSoft, padding: 12, borderRadius: radius.md },
  stepBtn: { width: 38, height: 38, borderRadius: 19, backgroundColor: colors.tealSoft, alignItems: 'center', justifyContent: 'center' },
  checkbox: { width: 22, height: 22, borderRadius: 7, borderWidth: 1.5, borderColor: colors.faint, alignItems: 'center', justifyContent: 'center', marginTop: 1 },
  iconCircle: { width: 42, height: 42, borderRadius: 21, backgroundColor: colors.card, alignItems: 'center', justifyContent: 'center', ...shadow },
});
