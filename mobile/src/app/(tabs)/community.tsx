import Ionicons from '@expo/vector-icons/Ionicons';
import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useState } from 'react';
import { Linking, Modal, Pressable, ScrollView, StyleSheet, View } from 'react-native';

import { CategoryBadge, SearchBar } from '@/components/Brand';
import { Button, Card, Chip, Empty, ErrorNote, Field, Row, Screen, Txt } from '@/components/ui';
import { useLoad } from '@/hooks/useLoad';
import { api, qs } from '@/lib/api';
import { useMe } from '@/lib/auth';
import { colors, radius, spacing, type CategoryKey } from '@/lib/theme';
import type { CommunityGroup, CommunityListing, CommunityListingType, GroupCategory } from '@/lib/types';

const TYPES: { value: '' | CommunityListingType; label: string }[] = [
  { value: '', label: 'All' },
  { value: 'help_request', label: 'Need help' },
  { value: 'help_offer', label: 'Offer help' },
  { value: 'giveaway', label: 'Free item' },
  { value: 'swap', label: 'Item swap' },
  { value: 'borrow', label: 'Borrow' },
  { value: 'lend', label: 'Lend' },
];

const PLATFORMS: { value: '' | 'swapnest' | 'whatsapp' | 'facebook' | 'telegram'; label: string }[] = [
  { value: '', label: 'All platforms' },
  { value: 'swapnest', label: 'SwapNest' },
  { value: 'whatsapp', label: 'WhatsApp' },
  { value: 'facebook', label: 'Facebook' },
  { value: 'telegram', label: 'Telegram' },
];

export default function CommunityTab() {
  const router = useRouter();
  const me = useMe();
  const [viewMode, setViewMode] = useState<'groups' | 'posts'>('groups');
  const [city, setCity] = useState(me.city || '');
  const [zip, setZip] = useState('');
  const [q, setQ] = useState('');
  const [listingType, setListingType] = useState<'' | CommunityListingType>('');

  // Group filters
  const [groupCategory, setGroupCategory] = useState('');
  const [groupPlatform, setGroupPlatform] = useState<'' | 'swapnest' | 'whatsapp' | 'facebook' | 'telegram'>('');
  const [groupLanguage, setGroupLanguage] = useState('');
  const [busyGroupId, setBusyGroupId] = useState<string | null>(null);

  // Register Group modal
  const [createOpen, setCreateOpen] = useState(false);
  const [newName, setNewName] = useState('');
  const [newDesc, setNewDesc] = useState('');
  const [newCategory, setNewCategory] = useState('local_families');
  const [newCity, setNewCity] = useState(me.city || '');
  const [newCountry, setNewCountry] = useState('');
  const [newLang, setNewLang] = useState('English');
  const [newPlatform, setNewPlatform] = useState<'swapnest' | 'whatsapp' | 'facebook' | 'telegram'>('swapnest');
  const [newInviteUrl, setNewInviteUrl] = useState('');
  const [newAuthorized, setNewAuthorized] = useState(true);
  const [createErr, setCreateErr] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  const categories = useLoad(() => api.get<GroupCategory[]>('/groups/categories'));
  const groups = useLoad(
    () =>
      api.get<CommunityGroup[]>(
        `/groups${qs({
          city: city.trim() || undefined,
          category: groupCategory || undefined,
          platform: groupPlatform || undefined,
          language: groupLanguage.trim() || undefined,
          q: q.trim() || undefined,
        })}`,
      ),
    [city, groupCategory, groupPlatform, groupLanguage, q],
  );

  const posts = useLoad(
    () =>
      api.get<CommunityListing[]>(
        `/community/listings${qs({
          city: city.trim() || undefined,
          zip_code: zip.trim() || undefined,
          listing_type: listingType || undefined,
          q: q.trim() || undefined,
        })}`,
      ),
    [city, zip, listingType, q],
  );

  const { reload: reloadGroups } = groups;
  const { reload: reloadPosts } = posts;
  useFocusEffect(
    useCallback(() => {
      void reloadGroups();
      void reloadPosts();
    }, [reloadGroups, reloadPosts]),
  );

  async function toggleJoin(g: CommunityGroup) {
    setBusyGroupId(g.id);
    try {
      if (g.joined_by_me) {
        await api.del(`/groups/${g.id}/join`);
      } else {
        await api.post(`/groups/${g.id}/join`, {});
      }
      await groups.reload();
    } finally {
      setBusyGroupId(null);
    }
  }

  async function submitNewGroup() {
    setCreateErr(null);
    if (newName.trim().length < 3 || newCity.trim().length < 2) {
      setCreateErr('Please enter a group name and city.');
      return;
    }
    setCreating(true);
    try {
      await api.post('/groups', {
        name: newName.trim(),
        description: newDesc.trim(),
        category: newCategory,
        city: newCity.trim(),
        country: newCountry.trim(),
        language: newLang.trim() || 'English',
        platform: newPlatform,
        invite_url: newPlatform === 'swapnest' ? '' : newInviteUrl.trim(),
        organizer_authorized: newAuthorized,
      });
      setCreateOpen(false);
      setNewName('');
      setNewDesc('');
      setNewInviteUrl('');
      await groups.reload();
    } catch (e) {
      setCreateErr(e instanceof Error ? e.message : 'Unable to register group');
    } finally {
      setCreating(false);
    }
  }

  const catList = categories.data ?? [];

  return (
    <Screen
      refreshing={groups.refreshing || posts.refreshing}
      onRefresh={() => {
        void groups.reload(true);
        void posts.reload(true);
      }}>
      <Row style={{ justifyContent: 'space-between', paddingTop: 8 }}>
        <View style={{ flex: 1 }}>
          <Txt v="h1">Community</Txt>
          <Txt color={colors.muted}>Discover nearby &amp; worldwide groups, neighbor help, giveaways &amp; circles.</Txt>
        </View>
        <Button
          small
          icon="add"
          title={viewMode === 'groups' ? 'Add Group' : 'Post'}
          onPress={() => (viewMode === 'groups' ? setCreateOpen(true) : router.push('/community/new'))}
        />
      </Row>

      <View style={styles.segment}>
        {(
          [
            ['groups', `Groups (${groups.data?.length ?? 0})`],
            ['posts', `Neighbor Posts (${posts.data?.length ?? 0})`],
          ] as const
        ).map(([key, label]) => (
          <Pressable
            key={key}
            onPress={() => setViewMode(key)}
            style={[styles.segBtn, viewMode === key && styles.segOn]}
            accessibilityRole="tab"
            accessibilityState={{ selected: viewMode === key }}>
            <Txt v="label" color={viewMode === key ? colors.white : colors.muted}>
              {label}
            </Txt>
          </Pressable>
        ))}
      </View>

      <Row gap={8} style={{ flexWrap: 'wrap' }}>
        <Chip label="Trusted Circles" icon="people-circle-outline" tone="mint" onPress={() => router.push('/circles')} />
        <Chip label="Swap Matches" icon="git-network-outline" tone="mint" onPress={() => router.push('/swaps')} />
        <Chip label="Saved Items" icon="bookmark-outline" tone="mint" onPress={() => router.push('/saved')} />
      </Row>

      {viewMode === 'groups' ? (
        <>
          <Card style={{ gap: 10 }}>
            <SearchBar value={q} onChangeText={setQ} placeholder="Search Telugu, cricket, potlucks, Buy Nothing..." />
            <Row gap={8}>
              <View style={{ flex: 2 }}>
                <Field label="City (leave blank for Worldwide)" value={city} onChangeText={setCity} placeholder="Everywhere" />
              </View>
              <View style={{ flex: 1 }}>
                <Field label="Language" value={groupLanguage} onChangeText={setGroupLanguage} placeholder="Any" />
              </View>
            </Row>
            <ScrollView horizontal showsHorizontalScrollIndicator={false}>
              <Row gap={8}>
                <Chip label="All categories" selected={groupCategory === ''} onPress={() => setGroupCategory('')} />
                {catList.map((c) => (
                  <Chip
                    key={c.key}
                    label={c.label}
                    selected={groupCategory === c.key}
                    onPress={() => setGroupCategory(c.key)}
                  />
                ))}
              </Row>
            </ScrollView>
            <ScrollView horizontal showsHorizontalScrollIndicator={false}>
              <Row gap={8}>
                {PLATFORMS.map((p) => (
                  <Chip
                    key={p.label}
                    label={p.label}
                    selected={groupPlatform === p.value}
                    onPress={() => setGroupPlatform(p.value)}
                  />
                ))}
              </Row>
            </ScrollView>
          </Card>

          <ErrorNote text={groups.error} />

          {(groups.data ?? []).length === 0 ? (
            <Empty
              icon="earth-outline"
              title="No matching community groups"
              body="Clear the city filter to browse worldwide groups, or register your own authorized local group.">
              <Button title="Register a Group" onPress={() => setCreateOpen(true)} />
            </Empty>
          ) : (
            (groups.data ?? []).map((g) => (
              <Card key={g.id} style={{ gap: 10 }}>
                <Row style={{ justifyContent: 'space-between' }}>
                  <Row gap={6}>
                    <View style={styles.platformBadge}>
                      <Txt v="caption" color={colors.violet} style={{ fontSize: 11 }}>
                        {g.platform.toUpperCase()}
                      </Txt>
                    </View>
                    <Txt v="caption" color={colors.muted}>
                      {g.language}
                    </Txt>
                  </Row>
                  <Txt v="caption" color={colors.muted}>
                    {g.city}
                    {g.country ? `, ${g.country}` : ''}
                  </Txt>
                </Row>
                <Txt v="h3">{g.name}</Txt>
                {!!g.description && <Txt v="small" color={colors.muted}>{g.description}</Txt>}
                <Row style={{ justifyContent: 'space-between', alignItems: 'center' }}>
                  <Txt v="caption" color={colors.muted}>
                    {g.member_count} {g.member_count === 1 ? 'member' : 'members'}
                    {g.organizer_authorized && g.platform !== 'swapnest' ? ' · Organizer authorized' : ''}
                  </Txt>
                  <Row gap={8}>
                    {g.invite_url ? (
                      <Button
                        small
                        variant="outline"
                        title="Open Group"
                        onPress={() => void Linking.openURL(g.invite_url)}
                      />
                    ) : null}
                    <Button
                      small
                      variant={g.joined_by_me ? 'outline' : 'primary'}
                      title={g.joined_by_me ? 'Joined' : 'Join'}
                      loading={busyGroupId === g.id}
                      onPress={() => void toggleJoin(g)}
                    />
                  </Row>
                </Row>
              </Card>
            ))
          )}
        </>
      ) : (
        <>
          <Card style={{ gap: 10 }}>
            <SearchBar value={q} onChangeText={setQ} placeholder="Search sofa, drill, ladder, moving..." />
            <Row gap={8}>
              <View style={{ flex: 2 }}>
                <Field label="City" value={city} onChangeText={setCity} placeholder="Everywhere" />
              </View>
              <View style={{ flex: 1 }}>
                <Field label="Postal / ZIP" value={zip} onChangeText={setZip} placeholder="Optional" />
              </View>
            </Row>
            <ScrollView horizontal showsHorizontalScrollIndicator={false}>
              <Row gap={8}>
                {TYPES.map((t) => (
                  <Chip
                    key={t.label}
                    label={t.label}
                    selected={listingType === t.value}
                    onPress={() => setListingType(t.value)}
                  />
                ))}
              </Row>
            </ScrollView>
          </Card>

          <ErrorNote text={posts.error} />

          {!posts.refreshing && (!posts.data || posts.data.length === 0) ? (
            <Empty
              icon="heart-outline"
              title="No community posts match"
              body="Try clearing your city filter or post a free help request, giveaway, swap, or tool to lend.">
              <Button title="Create free post" onPress={() => router.push('/community/new')} />
            </Empty>
          ) : (
            (posts.data ?? []).map((item) => (
              <Card key={item.id} onPress={() => router.push(`/community/${item.id}`)} style={{ gap: 8 }}>
                <Row style={{ justifyContent: 'space-between' }}>
                  <CategoryBadge category={(item.listing_type as CategoryKey) || 'help_request'} compact />
                  <Txt v="caption" color={colors.muted}>
                    {item.neighborhood ? `${item.neighborhood} · ` : ''}
                    {item.city}
                  </Txt>
                </Row>
                <Txt v="h3">{item.title}</Txt>
                <Txt v="small" color={colors.muted} numberOfLines={2}>
                  {item.description}
                </Txt>
                <Row style={{ justifyContent: 'space-between' }}>
                  <Txt v="caption" color={colors.muted}>
                    By {item.owner.name}
                  </Txt>
                  <Txt v="caption" color={colors.emerald}>
                    100% Free
                  </Txt>
                </Row>
              </Card>
            ))
          )}
        </>
      )}

      <Modal visible={createOpen} transparent animationType="fade" onRequestClose={() => setCreateOpen(false)}>
        <View style={styles.modalBackdrop}>
          <Card style={{ width: '100%', maxWidth: 460, maxHeight: '88%', gap: 10 }}>
            <Row style={{ justifyContent: 'space-between' }}>
              <Txt v="h2">Register Community Group</Txt>
              <Pressable onPress={() => setCreateOpen(false)}>
                <Ionicons name="close" size={22} color={colors.muted} />
              </Pressable>
            </Row>
            <ScrollView contentContainerStyle={{ gap: 10 }}>
              <Field label="Group name" value={newName} onChangeText={setNewName} placeholder="Charlotte Telugu Families" />
              <Field label="Description" value={newDesc} onChangeText={setNewDesc} placeholder="Potlucks, weekend cricket, local family help..." multiline />
              <Row gap={8}>
                <View style={{ flex: 1 }}>
                  <Field label="City" value={newCity} onChangeText={setNewCity} placeholder="Charlotte, NC" />
                </View>
                <View style={{ flex: 1 }}>
                  <Field label="Country" value={newCountry} onChangeText={setNewCountry} placeholder="USA" />
                </View>
              </Row>
              <Field label="Language" value={newLang} onChangeText={setNewLang} placeholder="Telugu / English" />
              <Txt v="caption" color={colors.muted}>Category</Txt>
              <ScrollView horizontal showsHorizontalScrollIndicator={false}>
                <Row gap={6}>
                  {catList.map((c) => (
                    <Chip key={c.key} label={c.label} selected={newCategory === c.key} onPress={() => setNewCategory(c.key)} />
                  ))}
                </Row>
              </ScrollView>
              <Txt v="caption" color={colors.muted}>Platform</Txt>
              <Row gap={6} style={{ flexWrap: 'wrap' }}>
                {(['swapnest', 'whatsapp', 'facebook', 'telegram'] as const).map((p) => (
                  <Chip key={p} label={p.toUpperCase()} selected={newPlatform === p} onPress={() => setNewPlatform(p)} />
                ))}
              </Row>
              {newPlatform !== 'swapnest' && (
                <>
                  <Field
                    label="Authorized invite link (HTTPS)"
                    value={newInviteUrl}
                    onChangeText={setNewInviteUrl}
                    placeholder={
                      newPlatform === 'whatsapp'
                        ? 'https://chat.whatsapp.com/...'
                        : newPlatform === 'telegram'
                          ? 'https://t.me/...'
                          : 'https://www.facebook.com/groups/...'
                    }
                  />
                  <Pressable onPress={() => setNewAuthorized((v) => !v)} style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
                    <Ionicons name={newAuthorized ? 'checkbox' : 'square-outline'} size={20} color={colors.violet} />
                    <Txt v="small" style={{ flex: 1 }}>
                      I am an organizer or authorized administrator permitted to list this group link.
                    </Txt>
                  </Pressable>
                </>
              )}
              <ErrorNote text={createErr} />
              <Button title="Publish Group" loading={creating} onPress={() => void submitNewGroup()} />
            </ScrollView>
          </Card>
        </View>
      </Modal>
    </Screen>
  );
}

const styles = StyleSheet.create({
  segment: { flexDirection: 'row', backgroundColor: colors.surface, borderRadius: 999, padding: 4, borderWidth: 1, borderColor: colors.line },
  segBtn: { flex: 1, alignItems: 'center', paddingVertical: 9, borderRadius: 999 },
  segOn: { backgroundColor: colors.violet },
  platformBadge: {
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: radius.pill,
    backgroundColor: colors.violetSoft,
  },
  modalBackdrop: {
    flex: 1,
    backgroundColor: 'rgba(20,16,35,0.45)',
    alignItems: 'center',
    justifyContent: 'center',
    padding: spacing.lg,
  },
});
