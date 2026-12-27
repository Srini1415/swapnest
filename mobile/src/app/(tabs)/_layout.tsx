import Ionicons from '@expo/vector-icons/Ionicons';
import * as Haptics from 'expo-haptics';
import { Tabs } from 'expo-router/js-tabs';
import type { ComponentProps } from 'react';
import { Platform, Pressable, StyleSheet, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Txt, type IconName } from '@/components/ui';
import { colors, shadow } from '@/lib/theme';

type TabBarProps = Parameters<NonNullable<ComponentProps<typeof Tabs>['tabBar']>>[0];

const TABS: Record<string, { label: string; icon: IconName; active: IconName }> = {
  index: { label: 'Explore', icon: 'compass-outline', active: 'compass' },
  activity: { label: 'My Activity', icon: 'list-outline', active: 'list' },
  post: { label: 'Post', icon: 'add-circle-outline', active: 'add-circle' },
  messages: { label: 'Messages', icon: 'chatbubbles-outline', active: 'chatbubbles' },
  profile: { label: 'Profile', icon: 'person-outline', active: 'person' },
};

function TabBar({ state, navigateToTab }: TabBarProps) {
  const insets = useSafeAreaInsets();
  return (
    <View pointerEvents="box-none" style={[styles.wrap, { paddingBottom: Math.max(insets.bottom, 12) }]}>
      <View style={styles.bar}>
        {state.routes.map((route, i) => {
          const tab = TABS[route.name];
          if (!tab) return null;
          const focused = state.index === i;
          return (
            <Pressable
              key={route.key}
              accessibilityRole="tab"
              accessibilityState={{ selected: focused }}
              accessibilityLabel={tab.label}
              onPress={() => {
                if (Platform.OS !== 'web') void Haptics.selectionAsync();
                if (!focused) navigateToTab(route.key);
              }}
              style={[styles.item, focused && styles.itemActive]}>
              <Ionicons name={focused ? tab.active : tab.icon} size={21} color={focused ? colors.white : colors.muted} />
              {focused && (
                <Txt v="label" color={colors.white} numberOfLines={1}>
                  {tab.label}
                </Txt>
              )}
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

export default function TabsLayout() {
  return (
    <Tabs tabBar={(props) => <TabBar {...props} />} screenOptions={{ headerShown: false, sceneStyle: { backgroundColor: colors.bg } }}>
      <Tabs.Screen name="index" />
      <Tabs.Screen name="activity" />
      <Tabs.Screen name="post" />
      <Tabs.Screen name="messages" />
      <Tabs.Screen name="profile" />
    </Tabs>
  );
}

const styles = StyleSheet.create({
  wrap: { position: 'absolute', left: 0, right: 0, bottom: 0, alignItems: 'center', paddingHorizontal: 14 },
  bar: {
    flexDirection: 'row',
    backgroundColor: colors.card,
    borderRadius: 999,
    padding: 6,
    gap: 2,
    width: '100%',
    maxWidth: 560,
    justifyContent: 'space-between',
    ...shadow,
    shadowOpacity: 0.14,
  },
  item: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 6, height: 46, borderRadius: 999, paddingHorizontal: 12 },
  itemActive: { backgroundColor: colors.teal, flexGrow: 1 },
});
