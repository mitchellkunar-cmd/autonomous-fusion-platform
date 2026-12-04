"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

const STORAGE_KEY = "afp.fusion.connection.v1";

interface FusionConnectionState {
  url: string;
  username: string;
  password: string;
  connected: boolean;
}

interface FusionConnectionContextValue extends FusionConnectionState {
  setProfile: (next: { url: string; username: string; password: string }) => void;
  disconnect: () => void;
}

const EMPTY: FusionConnectionState = {
  url: "",
  username: "",
  password: "",
  connected: false,
};

const FusionConnectionContext = createContext<FusionConnectionContextValue | null>(null);

export function FusionConnectionProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<FusionConnectionState>(EMPTY);

  useEffect(() => {
    try {
      const raw = sessionStorage.getItem(STORAGE_KEY);
      if (!raw) return;
      const parsed = JSON.parse(raw) as FusionConnectionState;
      if (parsed && parsed.url && parsed.username && parsed.password) {
        setState({ ...parsed, connected: true });
      }
    } catch {
      sessionStorage.removeItem(STORAGE_KEY);
    }
  }, []);

  const setProfile = useCallback(
    (next: { url: string; username: string; password: string }) => {
      const value: FusionConnectionState = { ...next, connected: true };
      setState(value);
      try {
        sessionStorage.setItem(STORAGE_KEY, JSON.stringify(value));
      } catch {
        // sessionStorage may be unavailable (private mode, quota) — keep in-memory state
      }
    },
    []
  );

  const disconnect = useCallback(() => {
    setState(EMPTY);
    try {
      sessionStorage.removeItem(STORAGE_KEY);
    } catch {
      // ignore
    }
  }, []);

  const value = useMemo<FusionConnectionContextValue>(
    () => ({ ...state, setProfile, disconnect }),
    [state, setProfile, disconnect]
  );

  return (
    <FusionConnectionContext.Provider value={value}>
      {children}
    </FusionConnectionContext.Provider>
  );
}

export function useFusionConnection(): FusionConnectionContextValue {
  const ctx = useContext(FusionConnectionContext);
  if (!ctx) {
    throw new Error("useFusionConnection must be used inside <FusionConnectionProvider>");
  }
  return ctx;
}
