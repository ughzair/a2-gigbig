import { useState } from "react";
import { useLoad, View } from "../components/common";
import { api, unwrap, type Schemas } from "../lib/api/client";

type Data = { job_title: string; intent: string; reply: string; slots: string[]; messages: { id: string; from: string; text: string }[] };

function Thread({ thread, reload }: { thread: Schemas["Thread"]; reload: () => void }) {
  const d = thread.data as unknown as Data;
  const [text, setText] = useState(d.reply);
  const [slot, setSlot] = useState("");
  const [error, setError] = useState("");
  async function decide(action: "approve" | "reject") {
    try {
      await unwrap(api.POST("/api/messages/{proposal_id}/decision", {
        params: { path: { proposal_id: thread.proposal_id } }, body: { action, text, slot },
      }));
      reload();
    } catch (e) {
      setError((e as Error).message);
    }
  }
  return (
    <section className="card">
      <h2>{d.job_title}</h2>
      {d.messages.map((m, i) => <p key={i} className={`bubble ${m.from}`}><strong>{m.from}:</strong> {m.text}</p>)}
      {thread.status === "awaiting_approval" ? (
        <>
          <p className="muted">Intent: {d.intent.replace("_", " ")}</p>
          <label>Suggested reply<textarea rows={4} value={text} onChange={(e) => setText(e.target.value)} /></label>
          {d.intent === "interview_request" && (
            <label>Hold a calendar slot
              <select value={slot} onChange={(e) => setSlot(e.target.value)}>
                <option value="">none</option>
                {d.slots.map((s) => <option key={s}>{s}</option>)}
              </select>
            </label>
          )}
          <div className="actions">
            <button onClick={() => decide("approve")}>Approve and send</button>
            <button className="danger" onClick={() => decide("reject")}>Discard</button>
          </div>
        </>
      ) : <p>Status: {thread.status}</p>}
      {error && <p className="error">{error}</p>}
    </section>
  );
}

export default function Messages() {
  const state = useLoad(async () => {
    await api.POST("/api/sync");
    return unwrap(api.GET("/api/messages"));
  });
  return (
    <>
      <h1>Messages</h1>
      <button className="secondary" onClick={() => state.reload()}>Check for replies</button>
      <View state={state}>
        {(threads) => threads.length
          ? <>{threads.map((t) => <Thread key={t.proposal_id + t.status} thread={t} reload={state.reload} />)}</>
          : <p className="card">No client replies yet.</p>}
      </View>
    </>
  );
}
