import { useState } from "react";
import { api, unwrap } from "../lib/api/client";
import EvidenceHover from "./EvidenceHover";
import type { JobData } from "./types";

export default function ApprovalPanel({ jobId, data, onDone }: {
  jobId: string; data: JobData; onDone: () => void;
}) {
  const draft = data.draft!;
  const [letter, setLetter] = useState(draft.cover_letter);
  const [editing, setEditing] = useState(false);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");

  async function decide(action: "approve" | "edit" | "reject") {
    setBusy(true);
    setNote("");
    try {
      const out = await unwrap(api.POST("/api/jobs/{job_id}/decision", {
        params: { path: { job_id: jobId } },
        body: { action, cover_letter: action === "edit" ? letter : "", reason },
      }));
      setNote(action === "edit" ? "Edit saved and checked again. Review it, then approve." : `Status: ${out.status}`);
      setEditing(false);
      onDone();
    } catch (e) {
      setNote((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function regenerate(index: number) {
    setBusy(true);
    try {
      const out = await unwrap(api.POST("/api/jobs/{job_id}/paragraphs/{index}", {
        params: { path: { job_id: jobId, index } },
      }));
      const parts = letter.split("\n\n");
      parts[index] = out.text;
      setLetter(parts.filter(Boolean).join("\n\n"));
      setEditing(true);
    } catch (e) {
      setNote((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card" aria-label="Approval">
      <h2>Draft</h2>
      {editing ? (
        <label>
          Cover letter
          <textarea rows={14} value={letter} onChange={(e) => setLetter(e.target.value)} />
        </label>
      ) : (
        draft.cover_letter.split("\n\n").map((p, i) => (
          <div key={i} className="para">
            <EvidenceHover text={p} evidence={data.evidence ?? []} />
            <button className="link" disabled={busy} onClick={() => regenerate(i)}>Regenerate paragraph</button>
          </div>
        ))
      )}
      {draft.screening_answers.map((a, i) => (
        <div key={i}><h3>Screening answer {i + 1}</h3><EvidenceHover text={a} evidence={data.evidence ?? []} /></div>
      ))}
      <h3>Checks</h3>
      <ul>
        <li>Critic: {data.critique?.approve ? "approved" : data.critique?.reasons.join("; ")}</li>
        <li>Compliance: {data.compliance?.reasons.join("; ") || "passed"}</li>
        <li>Unsupported claims removed from the first draft: {data.unsupported_before ?? 0}</li>
      </ul>
      <h3>Dry run: what will be sent</h3>
      <p>
        Price <strong>${data.price_quote?.amount}</strong>, cost <strong>{data.preview?.connects_cost} Connects</strong>.
      </p>
      <details><summary>Full payload</summary><pre>{JSON.stringify(data.preview?.would_send, null, 2)}</pre></details>
      <div className="actions">
        {editing ? (
          <>
            <button disabled={busy} onClick={() => decide("edit")}>Save edit</button>
            <button className="secondary" onClick={() => { setLetter(draft.cover_letter); setEditing(false); }}>Cancel</button>
          </>
        ) : (
          <>
            <button disabled={busy} onClick={() => decide("approve")}>Approve and send</button>
            <button className="secondary" onClick={() => { setLetter(draft.cover_letter); setEditing(true); }}>Edit</button>
          </>
        )}
      </div>
      <div className="actions">
        <label className="grow">Reason for rejecting
          <input value={reason} onChange={(e) => setReason(e.target.value)} />
        </label>
        <button className="danger" disabled={busy || !reason.trim()} onClick={() => decide("reject")}>Reject</button>
      </div>
      <p role="status">{note}</p>
    </section>
  );
}
