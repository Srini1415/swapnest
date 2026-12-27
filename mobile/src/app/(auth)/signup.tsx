import { router } from 'expo-router';
import { useState } from 'react';
import { Pressable, View } from 'react-native';

import { Button, Check, ErrorNote, Field, IconCircle, Row, Screen, Txt } from '@/components/ui';
import { useAuth } from '@/lib/auth';
import { errorText } from '@/lib/notify';
import { colors } from '@/lib/theme';

export default function Signup() {
  const { signup } = useAuth();
  const [displayName, setDisplayName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [city, setCity] = useState('Charlotte, NC');
  const [zipCode, setZipCode] = useState('');
  const [neighborhood, setNeighborhood] = useState('');
  const [isAdult, setIsAdult] = useState(false);
  const [terms, setTerms] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const canSubmit = displayName.trim().length >= 2 && email.includes('@') && password.length >= 8 && isAdult && terms;

  const submit = async () => {
    setBusy(true);
    setError(null);
    try {
      await signup({
        display_name: displayName.trim(),
        email: email.trim(),
        password,
        city: city.trim() || 'Charlotte, NC',
        zip_code: zipCode.trim(),
        neighborhood: neighborhood.trim(),
        accept_terms: terms,
        is_adult: isAdult,
      });
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen>
      <View style={{ paddingTop: 8 }}>
        <IconCircle name="chevron-back" onPress={() => (router.canGoBack() ? router.back() : router.replace('/welcome'))} />
      </View>
      <View style={{ gap: 6 }}>
        <Txt v="h1">Join SwapNest</Txt>
        <Txt color={colors.muted}>Free, no-payment local sharing for the Charlotte pilot. No social account required.</Txt>
      </View>
      <Field label="Display name" value={displayName} onChangeText={setDisplayName} placeholder="Alex M." autoComplete="name" />
      <Field
        label="Email"
        value={email}
        onChangeText={setEmail}
        autoCapitalize="none"
        keyboardType="email-address"
        placeholder="you@example.com"
      />
      <Field label="Password" value={password} onChangeText={setPassword} secureTextEntry placeholder="At least 8 characters" />
      <Row gap={10}>
        <View style={{ flex: 2 }}>
          <Field label="City" value={city} onChangeText={setCity} placeholder="Charlotte, NC" />
        </View>
        <View style={{ flex: 1 }}>
          <Field label="ZIP code" value={zipCode} onChangeText={setZipCode} keyboardType="number-pad" placeholder="28203" maxLength={10} />
        </View>
      </Row>
      <Field
        label="Neighborhood (approximate area)"
        value={neighborhood}
        onChangeText={setNeighborhood}
        placeholder="South End, NoDa, Plaza Midwood..."
        hint="Only your approximate neighborhood is shown publicly — never your exact street address."
      />
      <Check checked={isAdult} onChange={setIsAdult}>
        <Txt v="small" color={colors.muted}>
          I confirm I am 18 years or older (required for the initial pilot).
        </Txt>
      </Check>
      <Check checked={terms} onChange={setTerms}>
        <Txt v="small" color={colors.muted}>
          I agree to the{' '}
          <Txt v="label" color={colors.teal} style={{ textDecorationLine: 'underline' }}>
            Terms, Privacy Policy, and Community Rules
          </Txt>{' '}
          (free exchanges only; no payments, vehicles, rides, childcare, or hazardous work).
        </Txt>
      </Check>
      <Pressable onPress={() => router.push('/policies')}>
        <Txt v="label" color={colors.teal}>
          Read community rules &amp; safety policy
        </Txt>
      </Pressable>
      <ErrorNote text={error} />
      <Button title="Create account" onPress={submit} loading={busy} disabled={!canSubmit} />
    </Screen>
  );
}
