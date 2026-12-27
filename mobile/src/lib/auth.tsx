import AsyncStorage from '@react-native-async-storage/async-storage';
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';

import { api, setToken, setUnauthorizedHandler } from './api';
import type { ProfilePrivate } from './types';

const KEY = 'swapnest.token';

export type SignupPayload = {
  display_name: string;
  email: string;
  password: string;
  city: string;
  zip_code: string;
  neighborhood: string;
  accept_terms: boolean;
  is_adult: boolean;
};

type AuthState = {
  ready: boolean;
  user: ProfilePrivate | null;
  login: (email: string, password: string) => Promise<void>;
  signup: (data: SignupPayload) => Promise<void>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
  setUser: (u: ProfilePrivate) => void;
};

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(false);
  const [user, setUser] = useState<ProfilePrivate | null>(null);

  const logout = useCallback(async () => {
    setToken(null);
    setUser(null);
    await AsyncStorage.removeItem(KEY);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => void logout());
    (async () => {
      const saved = await AsyncStorage.getItem(KEY);
      if (saved) {
        setToken(saved);
        try {
          setUser(await api.get<ProfilePrivate>('/me'));
        } catch {
          setToken(null);
        }
      }
      setReady(true);
    })();
    return () => setUnauthorizedHandler(null);
  }, [logout]);

  const finish = useCallback(async (res: { token: string; user: ProfilePrivate }) => {
    setToken(res.token);
    await AsyncStorage.setItem(KEY, res.token);
    setUser(res.user);
  }, []);

  const value = useMemo<AuthState>(
    () => ({
      ready,
      user,
      setUser,
      logout,
      login: async (email, password) => finish(await api.post('/auth/login', { email, password })),
      signup: async (data) => finish(await api.post('/auth/signup', data)),
      refresh: async () => setUser(await api.get<ProfilePrivate>('/me')),
    }),
    [ready, user, logout, finish],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}

export function useMe(): ProfilePrivate {
  const { user } = useAuth();
  if (!user) throw new Error('Not signed in');
  return user;
}
