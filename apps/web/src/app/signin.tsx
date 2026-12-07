import { useState, type FormEvent } from "react";
import { api, unwrap, type Schemas } from "../lib/api/client";

export default function SignIn({ onSignedIn }: { onSignedIn: (me: Schemas["Me"]) => void }) {
  const [register, setRegister] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [persona, setPersona] = useState<"ai_engineer" | "web_developer" | "data_analyst">("ai_engineer");
  const [error, setError] = useState("");

  async function submit(e: FormEvent) {
    e.preventDefault();
    try {
      const session = await unwrap(register
        ? api.POST("/api/auth/register", { body: { email, password, persona } })
        : api.POST("/api/auth/login", { body: { email, password } }));
      localStorage.setItem("token", session.token);
      onSignedIn(session.user);
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <main className="narrow">
      <h1>GigBid</h1>
      <p>A freelancer copilot. It finds and drafts; you decide.</p>
      <form onSubmit={submit} className="card">
        <label>Email<input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></label>
        <label>Password<input type="password" required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} /></label>
        {register && (
          <label>Profile
            <select value={persona} onChange={(e) => setPersona(e.target.value as typeof persona)}>
              <option value="ai_engineer">AI/ML engineer</option>
              <option value="web_developer">Full-stack web developer</option>
              <option value="data_analyst">Data analyst</option>
            </select>
          </label>
        )}
        <button>{register ? "Create account" : "Sign in"}</button>
        <button type="button" className="link" onClick={() => setRegister(!register)}>
          {register ? "I already have an account" : "Create a new account"}
        </button>
        {error && <p className="error" role="alert">{error}</p>}
      </form>
    </main>
  );
}
