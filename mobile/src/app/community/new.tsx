import * as ImagePicker from 'expo-image-picker';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useRef, useState } from 'react';
import { ScrollView, View } from 'react-native';

import { BackHeader } from '@/components/BackHeader';
import { Button, Card, Chip, ErrorNote, Field, Row, Screen, Txt } from '@/components/ui';
import { api, uploadImage } from '@/lib/api';
import { useMe } from '@/lib/auth';
import { errorText, notify } from '@/lib/notify';
import { colors } from '@/lib/theme';
import type { CommunityListing, CommunityListingType } from '@/lib/types';

const TYPES: { value: CommunityListingType; label: string }[] = [
  { value: 'help_request', label: 'Need help' },
  { value: 'help_offer', label: 'Offer help' },
  { value: 'giveaway', label: 'Giveaway' },
  { value: 'swap', label: 'Item swap' },
  { value: 'borrow', label: 'Borrow' },
  { value: 'lend', label: 'Lend' },
];

const VALID_TYPES = new Set<CommunityListingType>(TYPES.map((t) => t.value));

export default function NewCommunityListing() {
  const me = useMe();
  const router = useRouter();
  const { type } = useLocalSearchParams<{ type?: string }>();
  const initialType: CommunityListingType =
    type && VALID_TYPES.has(type as CommunityListingType) ? (type as CommunityListingType) : 'help_request';
  const idempotencyKey = useRef<string | null>(null);
  const [listingType, setListingType] = useState<CommunityListingType>(initialType);
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [city, setCity] = useState(me.city || '');
  const [zipCode, setZipCode] = useState('');
  const [neighborhood, setNeighborhood] = useState('');
  const [scheduleNote, setScheduleNote] = useState('');
  const [helpCapacity, setHelpCapacity] = useState('2');
  const [offeredItem, setOfferedItem] = useState('');
  const [desiredItem, setDesiredItem] = useState('');
  const [photos, setPhotos] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const pickPhoto = async () => {
    const perm = await ImagePicker.requestMediaLibraryPermissionsAsync();
    if (!perm.granted) {
      notify('Permission needed', 'Allow photo access in Settings to attach an image.');
      return;
    }
    const res = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'], quality: 0.8 });
    if (res.canceled || !res.assets[0]) return;
    setBusy(true);
    setErr(null);
    try {
      const uploaded = await uploadImage(res.assets[0].uri, res.assets[0].mimeType ?? 'image/jpeg', 'listing');
      setPhotos((prev) => [...prev, uploaded.object_path]);
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setBusy(false);
    }
  };

  const submit = async () => {
    setBusy(true);
    setErr(null);
    if (!idempotencyKey.current) {
      idempotencyKey.current = `cl-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    }
    try {
      const created = await api.post<CommunityListing>('/community/listings', {
        listing_type: listingType,
        category: 'general',
        title,
        description,
        city,
        zip_code: zipCode,
        neighborhood,
        schedule_note: scheduleNote,
        help_capacity: listingType === 'help_request' || listingType === 'help_offer' ? Math.max(1, Number(helpCapacity) || 1) : 1,
        offered_item: offeredItem || undefined,
        desired_item: desiredItem || undefined,
        photos,
        idempotency_key: idempotencyKey.current,
      });
      router.replace(`/community/${created.id}`);
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen>
      <BackHeader title="Post to Community" />
      <Txt color={colors.muted}>100% free neighbor sharing. No payments, no home-exchange credits, no vehicle sharing.</Txt>

      <ScrollView horizontal showsHorizontalScrollIndicator={false}>
        <Row gap={8}>
          {TYPES.map((t) => (
            <Chip key={t.value} label={t.label} tone={listingType === t.value ? 'mint' : undefined} onPress={() => setListingType(t.value)} />
          ))}
        </Row>
      </ScrollView>

      <Card style={{ gap: 12 }}>
        <Field label="Title" value={title} onChangeText={setTitle} placeholder="Need 2 neighbors to help move a sofa" />
        <Field label="Details" multiline value={description} onChangeText={setDescription} placeholder="Describe what you need or are sharing" />
        <Row gap={8}>
          <View style={{ flex: 2 }}>
            <Field label="City" value={city} onChangeText={setCity} />
          </View>
          <View style={{ flex: 1 }}>
            <Field label="Postal / ZIP" value={zipCode} onChangeText={setZipCode} placeholder="Optional" />
          </View>
        </Row>
        <Field label="Neighborhood (approximate area only)" value={neighborhood} onChangeText={setNeighborhood} placeholder="e.g. Downtown, Midtown..." />
        <Field label="Schedule" value={scheduleNote} onChangeText={setScheduleNote} placeholder="Saturday 10 AM" />
        {(listingType === 'help_request' || listingType === 'help_offer') && (
          <Field label="Helpers needed / capacity" value={helpCapacity} onChangeText={setHelpCapacity} keyboardType="number-pad" />
        )}
        {(listingType === 'giveaway' || listingType === 'swap' || listingType === 'lend') && (
          <Field label="Item offered" value={offeredItem} onChangeText={setOfferedItem} placeholder="Cordless drill, oak table..." />
        )}
        {(listingType === 'swap' || listingType === 'borrow') && (
          <Field label="Item desired" value={desiredItem} onChangeText={setDesiredItem} placeholder="Step ladder, board games..." />
        )}
        <Row style={{ justifyContent: 'space-between' }}>
          <Txt v="caption" color={colors.muted}>
            {photos.length} private photo(s) attached (EXIF stripped)
          </Txt>
          <Button small variant="ghost" icon="image-outline" title="Add photo" onPress={pickPhoto} disabled={busy} />
        </Row>
        <ErrorNote text={err} />
        <Button title="Publish free post" loading={busy} disabled={!title.trim() || !description.trim() || city.trim().length < 2} onPress={submit} />
      </Card>
    </Screen>
  );
}
