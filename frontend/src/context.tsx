import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api } from "./api";
import { errorMessage } from "./hooks";
import type { ConsultantDetail, RequestCounts, Skill } from "./types";

interface AppState {
  me: ConsultantDetail | null;
  setMe: (me: ConsultantDetail) => void;
  skills: Skill[];
  reloadSkills: () => Promise<void>;
  counts: RequestCounts | null;
  reloadCounts: () => Promise<void>;
  error: string | null;
  reload: () => Promise<void>;
}

const Ctx = createContext<AppState | null>(null);

export function AppProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<ConsultantDetail | null>(null);
  const [skills, setSkills] = useState<Skill[]>([]);
  const [counts, setCounts] = useState<RequestCounts | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reloadSkills = useCallback(async () => setSkills(await api.skills()), []);
  const reloadCounts = useCallback(async () => {
    try {
      setCounts(await api.requestCounts());
    } catch {
      /* badge is best-effort */
    }
  }, []);

  const reload = useCallback(async () => {
    setError(null);
    try {
      const [meData, skillData] = await Promise.all([api.me(), api.skills()]);
      setMe(meData);
      setSkills(skillData);
      void reloadCounts();
    } catch (e) {
      setError(errorMessage(e));
    }
  }, [reloadCounts]);

  useEffect(() => {
    void reload();
    const t = window.setInterval(() => void reloadCounts(), 60_000);
    return () => window.clearInterval(t);
  }, [reload, reloadCounts]);

  return (
    <Ctx.Provider value={{ me, setMe, skills, reloadSkills, counts, reloadCounts, error, reload }}>
      {children}
    </Ctx.Provider>
  );
}

export function useApp(): AppState {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useApp must be used inside AppProvider");
  return ctx;
}
