import { NavLink, Route, Routes, useLocation } from "react-router-dom";
import { useEffect, useState } from "react";
import { api, token, unwrap, type Schemas } from "../lib/api/client";
import Analytics from "./analytics";
import Inbox from "./inbox";
import JobDetail from "./jobs";
import Messages from "./messages";
import Pipeline from "./pipeline";
import Runs from "./runs";
import Settings from "./settings";
import SignIn from "./signin";
import Studio from "./studio";

export default function App() {
  const [me, setMe] = useState<Schemas["Me"] | null>();
  const [health, setHealth] = useState<Schemas["Health"]>();

  const { pathname } = useLocation();
  useEffect(() => {
    if (!token()) { setMe(null); return; }
    unwrap(api.GET("/api/me")).then(setMe).catch(() => setMe(null));
  }, [pathname]);
  useEffect(() => {
    const check = () => unwrap(api.GET("/api/health")).then(setHealth).catch(() => setHealth(undefined));
    void check();
    const id = setInterval(check, 5000);
    return () => clearInterval(id);
  }, []);

  if (me === undefined) return <p role="status">Loading…</p>;
  if (me === null) return <SignIn onSignedIn={setMe} />;
  const signOut = () => { localStorage.removeItem("token"); setMe(null); };

  return (
    <>
      <header>
        <strong className="brand">GigBid</strong>
        <nav aria-label="Main">
          {[["/", "Inbox"], ["/pipeline", "Pipeline"], ["/messages", "Messages"], ["/analytics", "Analytics"], ["/settings", "Settings"]]
            .map(([to, label]) => <NavLink key={to} to={to} end>{label}</NavLink>)}
        </nav>
        <span className="muted">{me.persona.replace("_", " ")} · {me.connects ?? "–"} Connects</span>
        <button className="link" onClick={signOut}>Sign out</button>
      </header>
      {health?.marketplace === "unavailable" && (
        <div className="banner" role="alert" data-testid="degraded">
          Marketplace unavailable. Work is queued and will resume when it returns.
        </div>
      )}
      <main>
        {!me.settings.onboarded ? <Settings me={me} onSaved={setMe} onboarding /> : (
          <Routes>
            <Route path="/" element={<Inbox />} />
            <Route path="/jobs/:id" element={<JobDetail />} />
            <Route path="/studio/:id" element={<Studio />} />
            <Route path="/pipeline" element={<Pipeline />} />
            <Route path="/messages" element={<Messages />} />
            <Route path="/runs/:id" element={<Runs />} />
            <Route path="/analytics" element={<Analytics />} />
            <Route path="/settings" element={<Settings me={me} onSaved={setMe} />} />
            <Route path="*" element={<p>Page not found.</p>} />
          </Routes>
        )}
      </main>
      <footer className="muted">
        Model profile: {health?.model_profile} ({health?.llm ? "LLM on" : "rules only"}) · retrieval {health?.rag_variant}
      </footer>
    </>
  );
}
