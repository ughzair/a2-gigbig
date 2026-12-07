import { useCallback, useEffect, useState, type ReactNode } from "react";

export function useLoad<T>(load: () => Promise<T>, deps: unknown[] = [], every = 0) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState("");
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const reload = useCallback(
    () => load().then((d) => { setData(d); setError(""); }).catch((e: Error) => setError(e.message)),
    deps,
  );
  useEffect(() => {
    void reload();
    if (!every) return;
    const id = setInterval(reload, every);
    return () => clearInterval(id);
  }, [reload, every]);
  return { data, error, reload };
}

export function View<T>({ state, children }: {
  state: { data?: T; error: string };
  children: (data: T) => ReactNode;
}) {
  if (state.error) return <p className="error" role="alert">{state.error}</p>;
  if (state.data === undefined) return <p className="muted" role="status">Loading…</p>;
  return <>{children(state.data)}</>;
}

export const Badge = ({ tone = "", children }: { tone?: string; children: ReactNode }) => (
  <span className={`badge ${tone}`}>{children}</span>
);

export const riskTone = (r?: number | null) => (r == null ? "" : r >= 0.5 ? "bad" : r >= 0.3 ? "warn" : "good");
export const pct = (v?: number | null) => (v == null ? "–" : `${Math.round(v * 100)}%`);
