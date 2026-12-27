import Ionicons from '@expo/vector-icons/Ionicons';
import { router } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { Avatar, Button, Card, Chip, Divider, ErrorNote, Field, Row, Screen, Section, Txt } from '@/components/ui';
import { api } from '@/lib/api';
import { useAuth, useMe } from '@/lib/auth';
import { errorText, notify } from '@/lib/notify';
import { colors } from '@/lib/theme';
import type { DeletionRequestItem, ProfilePrivate, SignalStatus } from '@/lib/types';

function signalTone(status: SignalStatus): 'mint' | 'gold' | 'gray' | 'red' {
  if (status === 'verified') return 'mint';
  if (status === 'pending') return 'gold';
  if (status === 'revoked' || status === 'expired') return 'red';
  return 'gray';
}

export default function ProfileScreen() {
  const me = useMe();
  const { setUser, refresh, logout } = useAuth();
  const [editing, setEditing] = useState(false);
  const [displayName, setDisplayName] = useState(me.display_name);
  const [city, setCity] = useState(me.city);
  const [zipCode, setZipCode] = useState(me.zip_code);
  const [neighborhood, setNeighborhood] = useState(me.neighborhood);
  const [bio, setBio] = useState(me.bio);
  const [busy, setBusy] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [deletionStatus, setDeletionStatus] = useState<string | null>(null);

  const onRefresh = async () => {
    setRefreshing(true);
    try {
      await refresh();
    } finally {
      setRefreshing(false);
    }
  };

  const saveProfile = async () => {
    setBusy(true);
    setError(null);
    try {
      const updated = await api.patch<ProfilePrivate>('/me', {
        display_name: displayName.trim(),
        city: city.trim(),
        zip_code: zipCode.trim(),
        neighborhood: neighborhood.trim(),
        bio: bio.trim(),
      });
      setUser(updated);
      setEditing(false);
      notify('Profile saved', 'Your neighborhood profile has been updated.');
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  };

  const requestDeletion = async () => {
    setBusy(true);
    setError(null);
    try {
      const res = await api.post<DeletionRequestItem>('/me/deletion-requests', {
        reason: 'Requested from mobile profile settings',
      });
      setDeletionStatus(res.status);
      notify('Deletion requested', 'Your account deletion request has been logged.');
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  };

  const memberYear = me.member_since ? new Date(me.member_since).getFullYear() : new Date().getFullYear();

  return (
    <Screen refreshing={refreshing} onRefresh={onRefresh}>
      <View style={{ paddingTop: 8 }}>
        <Txt v="h1">Profile</Txt>
      </View>

      <Card style={{ gap: 14 }}>
        <Row gap={14}>
          <Avatar uri={me.avatar_url} size={60} />
          <View style={{ flex: 1, gap: 2 }}>
            <Txt v="h2">{me.display_name}</Txt>
            <Txt v="small" color={colors.muted}>
              {[me.neighborhood, me.city, me.zip_code].filter(Boolean).join(' · ') || 'Charlotte, NC'}
            </Txt>
            <Txt v="small" color={colors.faint}>
              Member since {memberYear} · {me.completed_exchanges_count} completed exchanges
            </Txt>
          </View>
        </Row>
        {!!me.bio && !editing && <Txt v="body">{me.bio}</Txt>}
        <Row gap={8}>
          <Button
            title={editing ? 'Cancel' : 'Edit profile'}
            variant="outline"
            small
            onPress={() => {
              setEditing(!editing);
              setError(null);
            }}
          />
          <Button title="Policies & Support" variant="ghost" small onPress={() => router.push('/policies')} />
        </Row>
      </Card>

      {editing && (
        <Card style={{ gap: 12 }}>
          <Txt v="h3">Edit profile</Txt>
          <Field label="Display name" value={displayName} onChangeText={setDisplayName} />
          <Row gap={10}>
            <View style={{ flex: 2 }}>
              <Field label="City" value={city} onChangeText={setCity} />
            </View>
            <View style={{ flex: 1 }}>
              <Field label="ZIP code" value={zipCode} onChangeText={setZipCode} keyboardType="number-pad" />
            </View>
          </Row>
          <Field label="Neighborhood" value={neighborhood} onChangeText={setNeighborhood} placeholder="South End, NoDa..." />
          <Field label="Short bio" value={bio} onChangeText={setBio} multiline placeholder="What you enjoy sharing or helping with..." />
          <ErrorNote text={error} />
          <Button title="Save changes" onPress={saveProfile} loading={busy} disabled={displayName.trim().length < 2} />
        </Card>
      )}

      <Section title="Trust & verification signals">
        <Card style={{ gap: 12 }}>
          <Txt v="small" color={colors.muted}>
            Independent, consent-based signals managed by the server. Verification confirms specific facts, not personal safety.
          </Txt>
          {me.verification_signals.map((sig, idx) => (
            <View key={sig.signal_type} style={{ gap: 6 }}>
              {idx > 0 && <Divider />}
              <Row style={{ justifyContent: 'space-between', paddingTop: idx > 0 ? 6 : 0 }}>
                <Txt v="h3">{sig.label}</Txt>
                <Chip label={sig.status} tone={signalTone(sig.status)} />
              </Row>
              <Txt v="small" color={colors.muted}>
                {sig.scope}
              </Txt>
            </View>
          ))}
        </Card>
      </Section>

      <Section title="Account & privacy">
        <Card style={{ gap: 12 }}>
          <Row style={{ justifyContent: 'space-between' }}>
            <Txt v="small" color={colors.muted}>
              Private email (never shown publicly)
            </Txt>
            <Txt v="label">{me.email}</Txt>
          </Row>
          <Row style={{ justifyContent: 'space-between' }}>
            <Txt v="small" color={colors.muted}>
              Terms &amp; Privacy consent
            </Txt>
            <Txt v="label">{me.consent_terms_version}</Txt>
          </Row>
          <Divider />
          {deletionStatus ? (
            <Row gap={8}>
              <Ionicons name="checkmark-circle" size={18} color={colors.teal} />
              <Txt v="small" color={colors.teal}>
                Account deletion status: {deletionStatus}
              </Txt>
            </Row>
          ) : (
            <Button title="Request account deletion" variant="danger" small onPress={requestDeletion} loading={busy} />
          )}
          <Button title="Sign out" variant="outline" onPress={() => void logout()} />
        </Card>
      </Section>
    </Screen>
  );
}
