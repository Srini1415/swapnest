import Ionicons from '@expo/vector-icons/Ionicons';
import { Image } from 'expo-image';
import * as ImagePicker from 'expo-image-picker';
import { router } from 'expo-router';
import { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, View } from 'react-native';

import { BackHeader } from '@/components/BackHeader';
import { RangePicker, defaultWindow } from '@/components/RangePicker';
import { Button, Card, Check, Chip, ErrorNote, Field, Row, Screen, Section, Stepper, Toggle, Txt } from '@/components/ui';
import { api } from '@/lib/api';
import { fmtRange } from '@/lib/format';
import { errorText } from '@/lib/notify';
import { colors, radius } from '@/lib/theme';
import type { Home, HouseRules } from '@/lib/types';

const AMENITIES = ['Wi-Fi', 'Kitchen', 'Washer', 'Parking', 'Air conditioning', 'Workspace', 'TV', 'Pool', 'Garden', 'Kid friendly'];
const SAMPLES = [
  'https://images.unsplash.com/photo-1568605114967-8130f3a36994?w=1200',
  'https://images.unsplash.com/photo-1570129477492-45c003edd2be?w=1200',
  'https://images.unsplash.com/photo-1502672260266-1c1ef2d93688?w=1200',
];

type Window = { start: string; end: string };

export default function NewListing() {
  const [photos, setPhotos] = useState<string[]>([]);
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [city, setCity] = useState('');
  const [state, setState] = useState('');
  const [bedrooms, setBedrooms] = useState(2);
  const [bathrooms, setBathrooms] = useState(1);
  const [sleeps, setSleeps] = useState(4);
  const [credits, setCredits] = useState('40');
  const [amenities, setAmenities] = useState<string[]>(['Wi-Fi', 'Kitchen']);
  const [rules, setRules] = useState<HouseRules>({ smoking: false, pets: false, parties: false, children: true, quiet_hours: '10pm - 7am' });
  const [rulesNote, setRulesNote] = useState('');
  const [car, setCar] = useState(false);
  const [petCare, setPetCare] = useState(false);
  const [insured, setInsured] = useState(false);
  const [windows, setWindows] = useState<Window[]>([]);
  const [range, setRange] = useState<[string | null, string | null]>(defaultWindow());
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const pick = async () => {
    const res = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'], allowsMultipleSelection: true, quality: 0.6, base64: true });
    if (res.canceled) return;
    const added = res.assets.map((a) => (a.base64 ? `data:${a.mimeType ?? 'image/jpeg'};base64,${a.base64}` : a.uri));
    setPhotos((p) => [...p, ...added].slice(0, 10));
  };

  const addWindow = () => {
    const [start, end] = range;
    if (!start || !end) return;
    setWindows((w) => [...w, { start, end }].sort((a, b) => a.start.localeCompare(b.start)));
    setRange([null, null]);
  };

  const cpn = parseInt(credits, 10);
  const missing = !title.trim() ? 'Add a title' : !city.trim() ? 'Add a city' : !(cpn >= 10 && cpn <= 500) ? 'Credits per night must be 10–500' : !insured ? 'Confirm your home insurance' : null;

  const submit = async () => {
    setBusy(true);
    setErr(null);
    try {
      const home = await api.post<Home>('/homes', {
        title: title.trim(),
        description: description.trim(),
        city: city.trim(),
        state: state.trim(),
        bedrooms,
        bathrooms,
        sleeps,
        credits_per_night: cpn,
        photos,
        amenities,
        house_rules: rules,
        house_rules_note: rulesNote.trim(),
        car_included: car,
        pet_care: petCare,
        insured,
        availability: windows.map((w) => ({ ...w, min_nights: 2 })),
      });
      router.replace({ pathname: '/home/[id]', params: { id: home.id } });
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen>
      <BackHeader title="List your home" />

      <Section title="Photos">
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 10 }}>
          {photos.map((uri, i) => (
            <View key={i}>
              <Image source={{ uri }} style={styles.photo} contentFit="cover" />
              <Pressable accessibilityLabel="remove photo" onPress={() => setPhotos((p) => p.filter((_, j) => j !== i))} style={styles.remove}>
                <Ionicons name="close" size={14} color={colors.white} />
              </Pressable>
            </View>
          ))}
          <Pressable onPress={pick} style={[styles.photo, styles.add]}>
            <Ionicons name="camera-outline" size={24} color={colors.teal} />
            <Txt v="label" color={colors.teal}>
              Add photos
            </Txt>
          </Pressable>
        </ScrollView>
        <Button small variant="ghost" icon="images-outline" title="Use sample photos" onPress={() => setPhotos((p) => [...p, ...SAMPLES].slice(0, 10))} />
      </Section>

      <Card style={{ gap: 14 }}>
        <Field label="Title" placeholder="Sunny bungalow near downtown" value={title} onChangeText={setTitle} />
        <Field label="Description" multiline placeholder="What makes your place special?" value={description} onChangeText={setDescription} />
        <Row gap={10}>
          <View style={{ flex: 2 }}>
            <Field label="City" placeholder="Raleigh" value={city} onChangeText={setCity} />
          </View>
          <View style={{ flex: 1 }}>
            <Field label="State" placeholder="NC" autoCapitalize="characters" value={state} onChangeText={setState} />
          </View>
        </Row>
        <Counter label="Bedrooms" value={bedrooms} onChange={setBedrooms} min={0} max={20} />
        <Counter label="Bathrooms" value={bathrooms} onChange={setBathrooms} min={0} max={20} />
        <Counter label="Sleeps" value={sleeps} onChange={setSleeps} min={1} max={30} />
        <Field label="Credits per night" keyboardType="number-pad" value={credits} onChangeText={setCredits} hint="Most homes earn 30–80 credits a night." />
      </Card>

      <Section title="Amenities">
        <Row gap={8} style={{ flexWrap: 'wrap' }}>
          {AMENITIES.map((a) => (
            <Chip key={a} label={a} selected={amenities.includes(a)} onPress={() => setAmenities((s) => (s.includes(a) ? s.filter((x) => x !== a) : [...s, a]))} />
          ))}
        </Row>
      </Section>

      <Section title="House rules">
        <Card style={{ gap: 4 }}>
          <Toggle icon="flame-outline" label="Smoking allowed" value={rules.smoking} onChange={(smoking) => setRules({ ...rules, smoking })} />
          <Toggle icon="paw-outline" label="Pets allowed" value={rules.pets} onChange={(pets) => setRules({ ...rules, pets })} />
          <Toggle icon="musical-notes-outline" label="Parties allowed" value={rules.parties} onChange={(parties) => setRules({ ...rules, parties })} />
          <Toggle icon="happy-outline" label="Children welcome" value={rules.children} onChange={(children) => setRules({ ...rules, children })} />
          <Field label="Quiet hours" value={rules.quiet_hours} onChangeText={(quiet_hours) => setRules({ ...rules, quiet_hours })} />
          <Field label="Anything else guests should know?" multiline value={rulesNote} onChangeText={setRulesNote} />
        </Card>
        <Card style={{ gap: 4 }}>
          <Toggle icon="car-outline" label="Car included" sub="Guests can use your car" value={car} onChange={setCar} />
          <Toggle icon="heart-outline" label="Pet care needed" sub="Guests look after your pet" value={petCare} onChange={setPetCare} />
        </Card>
      </Section>

      <Section title="Away dates">
        <Txt color={colors.muted}>When will your home be free? It shows in search only for these dates.</Txt>
        <Row gap={6} style={{ flexWrap: 'wrap' }}>
          {windows.map((w, i) => (
            <Chip key={i} icon="close" tone="mint" label={fmtRange(w.start, w.end)} onPress={() => setWindows((s) => s.filter((_, j) => j !== i))} />
          ))}
        </Row>
        <Card>
          <RangePicker start={range[0]} end={range[1]} onChange={(s, e) => setRange([s, e])} />
        </Card>
        <Button variant="light" icon="add" title={range[0] && range[1] ? `Add ${fmtRange(range[0], range[1])}` : 'Pick start and end dates'} disabled={!range[1]} onPress={addWindow} />
      </Section>

      <Check checked={insured} onChange={setInsured}>
        <Txt>I confirm my home insurance covers home-exchange guests.</Txt>
      </Check>
      <ErrorNote text={err} />
      <Button title={missing ?? 'Publish listing'} disabled={!!missing} loading={busy} onPress={submit} />
    </Screen>
  );
}

function Counter({ label, ...props }: { label: string; value: number; onChange: (n: number) => void; min: number; max: number }) {
  return (
    <Row style={{ justifyContent: 'space-between' }}>
      <Txt v="medium">{label}</Txt>
      <Stepper {...props} />
    </Row>
  );
}

const styles = StyleSheet.create({
  photo: { width: 120, height: 96, borderRadius: radius.md, backgroundColor: colors.tealSoft },
  add: { alignItems: 'center', justifyContent: 'center', gap: 4, borderWidth: 1.5, borderColor: colors.teal, borderStyle: 'dashed' },
  remove: { position: 'absolute', top: 6, right: 6, width: 22, height: 22, borderRadius: 11, backgroundColor: 'rgba(0,0,0,0.6)', alignItems: 'center', justifyContent: 'center' },
});
