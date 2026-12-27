import { router } from 'expo-router';
import { useState } from 'react';
import { Pressable, View } from 'react-native';

import { Button, ErrorNote, Field, IconCircle, Screen, Txt } from '@/components/ui';
import { useAuth } from '@/lib/auth';
import { errorText } from '@/lib/notify';
import { colors } from '@/lib/theme';

export default function Login() {
  const { login } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async () => {
    setBusy(true);
    setError(null);
    try {
      await login(email.trim(), password);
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
        <Txt v="h1">Welcome back</Txt>
        <Txt color={colors.muted}>Sign in to your Charlotte neighborhood account.</Txt>
      </View>
      <Field
        label="Email"
        value={email}
        onChangeText={setEmail}
        autoCapitalize="none"
        keyboardType="email-address"
        autoComplete="email"
        placeholder="you@example.com"
      />
      <Field label="Password" value={password} onChangeText={setPassword} secureTextEntry placeholder="••••••••" onSubmitEditing={submit} />
      <ErrorNote text={error} />
      <Button title="Sign in" onPress={submit} loading={busy} disabled={!email.trim() || !password} />
      {__DEV__ && (
        <Pressable
          onPress={() => {
            setEmail('srini@example.com');
            setPassword('password123');
          }}
          style={{ backgroundColor: colors.tealSoft, padding: 14, borderRadius: 16 }}>
          <Txt v="label" color={colors.teal}>
            Dev sample account (requires SEED_ON_START=1)
          </Txt>
          <Txt v="small" color={colors.teal}>
            Tap to fill: srini@example.com / password123
          </Txt>
        </Pressable>
      )}
      <Pressable onPress={() => router.replace('/signup')}>
        <Txt v="label" color={colors.teal} center>
          New here? Create an account
        </Txt>
      </Pressable>
    </Screen>
  );
}
