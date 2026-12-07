import { useState, type FormEvent } from "react";
import { useLoad, View } from "../components/common";
import { api, token, unwrap, type Schemas } from "../lib/api/client";

export default function Settings({ me, onSaved, onboarding = false }: {
  me: Schemas["Me"]; onSaved: (me: Schemas["Me"]) => void; onboarding?: boolean;
}) {
  const [s, setS] = useState(me.settings);
  const [note, setNote] = useState("");
  const memory = useLoad(() => unwrap(api.GET("/api/memory")));
  const num = (key: "hourly_rate" | "min_budget" | "weekly_connects", label: string) => (
    <label>{label}
      <input type="number" min={0} value={s.profile[key]} onChange={(e) => setS({ ...s, profile: { ...s.profile, [key]: Number(e.target.value) } })} />
    </label>
  );

  async function save(e: FormEvent) {
    e.preventDefault();
    try {
      onSaved(await unwrap(api.PUT("/api/settings", { body: { ...s, onboarded: true } })));
      setNote("Saved.");
    } catch (err) {
      setNote((err as Error).message);
    }
  }
  async function upload(file?: File) {
    if (!file) return;
    const body = new FormData();
    body.append("file", file);
    const r = await fetch("/api/portfolio", { method: "POST", body, headers: { Authorization: `Bearer ${token()}` } });
    const out = await r.json();
    setNote(out.status ?? out.detail);
  }
  async function forget(kind: string, key: string) {
    await api.DELETE("/api/memory/{kind}/{key}", { params: { path: { kind, key } } });
    void memory.reload();
  }

  return (
    <>
      <h1>{onboarding ? "Set up your profile" : "Settings"}</h1>
      <form className="card" onSubmit={save}>
        <label>Marketplace
          <select value={s.marketplace} onChange={(e) => setS({ ...s, marketplace: e.target.value as "gigsim" | "upwork" })}>
            <option value="gigsim">GigSim (simulator)</option>
            <option value="upwork" disabled>Upwork (needs OAuth, not enabled here)</option>
          </select>
        </label>
        {num("hourly_rate", "Hourly rate (USD)")}
        {num("min_budget", "Minimum budget (USD)")}
        {num("weekly_connects", "Weekly Connects budget")}
        <label>Saved searches (one per line, empty means all jobs)
          <textarea rows={3} value={s.searches.join("\n")} onChange={(e) => setS({ ...s, searches: e.target.value.split("\n") })} />
        </label>
        <label>Autonomy
          <select value={s.autonomy} onChange={(e) => setS({ ...s, autonomy: e.target.value as "ask" | "auto_skip" })}>
            <option value="ask">Ask me about everything</option>
            <option value="auto_skip">Auto-skip low-fit jobs (never auto-send)</option>
          </select>
        </label>
        <label>Upload portfolio work (Markdown, PDF or code)
          <input type="file" accept=".md,.pdf,.py,.ts,.txt,.sql" onChange={(e) => upload(e.target.files?.[0])} />
        </label>
        <button>{onboarding ? "Finish setup" : "Save"}</button>
        <p role="status">{note}</p>
      </form>
      {!onboarding && (
        <section className="card">
          <h2>What GigBid has learned</h2>
          <View state={memory}>
            {(m) => (
              <ul>
                {!m.style.length && !m.outcomes.length && <li>Nothing yet. A style rule needs the same edit twice.</li>}
                {m.style.map((r) => <li key={String(r.key)}>{String(r.text)} <button className="link" onClick={() => forget("style", String(r.key))}>Delete</button></li>)}
                {m.outcomes.map((r) => <li key={String(r.key)}>{String(r.category)}: {String(r.status)}, “{String(r.opening)}” <button className="link" onClick={() => forget("outcomes", String(r.key))}>Delete</button></li>)}
              </ul>
            )}
          </View>
        </section>
      )}
    </>
  );
}
