import { useEffect, useState } from "react";
import { token, type Schemas } from "../lib/api/client";

/** Live node-by-node progress over Server-Sent Events. */
export default function RunTimeline({ jobId }: { jobId: string }) {
  const [events, setEvents] = useState<Schemas["Event"][]>([]);
  const [done, setDone] = useState("");
  useEffect(() => {
    setEvents([]);
    setDone("");
    const source = new EventSource(`/api/runs/${jobId}/stream?token=${encodeURIComponent(token())}`);
    source.onmessage = (m) => {
      const e = JSON.parse(m.data) as Schemas["Event"];
      setEvents((all) => (all.some((x) => x.seq === e.seq) ? all : [...all, e]));
    };
    source.addEventListener("done", (m) => {
      setDone(JSON.parse((m as MessageEvent).data).status);
      source.close();
    });
    return () => source.close();
  }, [jobId]);
  return (
    <>
      <ol className="timeline">
        {events.map((e) => (
          <li key={e.seq}>
            <strong>{e.node}</strong> {e.tool ? <code>{e.tool}</code> : e.summary}
            <span className="muted"> {e.tool ? `${e.result} · ${e.ms} ms` : e.tokens ? `${e.tokens} tokens` : ""}</span>
          </li>
        ))}
      </ol>
      <p role="status" className="muted">{done ? `Run finished: ${done}` : "Waiting for events…"}</p>
    </>
  );
}
