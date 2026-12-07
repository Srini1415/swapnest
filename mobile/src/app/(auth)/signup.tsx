import { router } from 'expo-router';
import { useState } from 'react';
import { Pressable, View } from 'react-native';

import { Button, Check, ErrorNote, Field, IconCircle, Screen, Txt } from '@/components/ui';
import { useAuth } from '@/lib/auth';
import { errorText } from '@/lib/notify';
import { colors } from '@/lib/theme';

export default function Signup() {
  const { signup } = useAuth();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [city, setCity] = useState('');
  const [terms, setTerms] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async () => {
    setBusy(true);
    setError(null);
    try {
      await signup({ name: name.trim(), email: email.trim(), password, city: city.trim(), accept_terms: terms });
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
        <Txt color={colors.muted}>You start with 300 credits, enough for about a week away.</Txt>
      </View>
      <Field label="Full name" value={name} onChangeText={setName} placeholder="Srini Vas" autoComplete="name" />
      <Field label="Email" value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" placeholder="you@example.com" />
      <Field label="Password" value={password} onChangeText={setPassword} secureTextEntry placeholder="At least 8 characters" />
      <Field label="Home city" value={city} onChangeText={setCity} placeholder="Raleigh, NC" />
      <Check checked={terms} onChange={setTerms}>
        <Txt v="small" color={colors.muted}>
          I agree to the{' '}
          <Txt v="label" color={colors.teal} style={{ textDecorationLine: 'underline' }}>
            Terms of Service and Community rules
          </Txt>
          , and I own or am allowed to host guests in any home I list.
        </Txt>
      </Check>
      <Pressable onPress={() => router.push('/policies')}>
        <Txt v="label" color={colors.teal}>
          Read the rules first
        </Txt>
      </Pressable>
      <ErrorNote text={error} />
      <Button title="Create account" onPress={submit} loading={busy} disabled={!name || !email || password.length < 8 || !terms} />
    </Screen>
  );
}
