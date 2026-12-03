import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import {
  api,
  getApiToken,
  setApiToken,
  STREAM_BASE_URL,
  UserBundle,
  UserRole,
} from '../services/api';

interface Toast {
  id: number;
  title: string;
  body?: string;
}

interface AuthContextValue {
  bundle: UserBundle | null;
  loading: boolean;
  liveTick: number;
  toasts: Toast[];
  pushToast: (title: string, body?: string) => void;
  login: (email: string, password: string) => Promise<UserBundle>;
  register: (payload: {
    email: string;
    password: string;
    display_name: string;
    business_name: string;
    role: UserRole;
    category: string;
    description: string;
  }) => Promise<UserBundle>;
  logout: () => void;
  refreshMe: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [bundle, setBundle] = useState<UserBundle | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [liveTick, setLiveTick] = useState<number>(0);
  const [toasts, setToasts] = useState<Toast[]>([]);

  const pushToast = useCallback((title: string, body?: string) => {
    const id = Date.now() + Math.floor(Math.random() * 1000);
    setToasts((prev) => [...prev, { id, title, body }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4500);
  }, []);

  const refreshMe = useCallback(async () => {
    if (!getApiToken()) {
      setBundle(null);
      setLoading(false);
      return;
    }
    try {
      const data = await api.getMe();
      setBundle(data);
    } catch {
      setApiToken(null);
      setBundle(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshMe();
  }, [refreshMe]);

  // SSE live updates
  useEffect(() => {
    const token = getApiToken();
    if (!token || !bundle) return;

    const es = new EventSource(`${STREAM_BASE_URL}?token=${encodeURIComponent(token)}`);
    es.onmessage = (ev) => {
      try {
        const parsed = JSON.parse(ev.data);
        if (parsed.type === 'deal_confirmed') {
          pushToast('Deal Confirmed!', `Reach Score updated to ${parsed.data?.reach_score ?? ''}/100`);
          setLiveTick((t) => t + 1);
          refreshMe();
        } else if (parsed.type === 'negotiation_updated') {
          pushToast('Agent Update', `Negotiation #${parsed.data?.negotiation_id} -> ${parsed.data?.state}`);
          setLiveTick((t) => t + 1);
          refreshMe();
        } else if (parsed.type === 'demo_fast_forward') {
          pushToast('Demo Fast-Forward', `Progressed ${parsed.data?.progressed ?? 0} negotiation(s)`);
          setLiveTick((t) => t + 1);
          refreshMe();
        }
      } catch {
        // ignore keepalive
      }
    };
    return () => es.close();
  }, [bundle?.user.id, pushToast, refreshMe]);

  const login = async (email: string, password: string) => {
    const res = await api.login(email, password);
    setApiToken(res.access_token);
    const me = await api.getMe();
    setBundle(me);
    return me;
  };

  const register = async (payload: {
    email: string;
    password: string;
    display_name: string;
    business_name: string;
    role: UserRole;
    category: string;
    description: string;
  }) => {
    const res = await api.register(payload);
    setApiToken(res.access_token);
    const me = await api.getMe();
    setBundle(me);
    return me;
  };

  const logout = () => {
    setApiToken(null);
    setBundle(null);
  };

  return (
    <AuthContext.Provider
      value={{
        bundle,
        loading,
        liveTick,
        toasts,
        pushToast,
        login,
        register,
        logout,
        refreshMe,
      }}
    >
      {children}
      <div className="toast-stack">
        {toasts.map((t) => (
          <div key={t.id} className="toast-item">
            <strong>{t.title}</strong>
            {t.body && <div style={{ fontSize: '0.78rem', color: 'var(--muted)', marginTop: 2 }}>{t.body}</div>}
          </div>
        ))}
      </div>
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
