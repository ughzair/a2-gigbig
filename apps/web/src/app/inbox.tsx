import { useState } from "react";
import { Link } from "react-router-dom";
import { Badge, pct, riskTone, useLoad, View } from "../components/common";
import { api, unwrap } from "../lib/api/client";

export default function Inbox() {
  const jobs = useLoad(() => unwrap(api.GET("/api/jobs")), [], 3000);
  const [filter, setFilter] = useState("all");
  const [note, setNote] = useState("");

  async function scan() {
    setNote("Scanning saved searches…");
    try {
      setNote((await unwrap(api.POST("/api/jobs/scan"))).status);
    } catch (e) {
      setNote((e as Error).message);
    }
    void jobs.reload();
  }
  async function skip(id: string) {
    await api.POST("/api/jobs/{job_id}/skip", { params: { path: { job_id: id } } });
    void jobs.reload();
  }

  return (
    <>
      <div className="toolbar">
        <h1>Job inbox</h1>
        <label>Show
          <select value={filter} onChange={(e) => setFilter(e.target.value)}>
            {["all", "awaiting_approval", "watch", "skipped", "submitted"].map((f) => <option key={f} value={f}>{f.replace("_", " ")}</option>)}
          </select>
        </label>
        <button onClick={scan}>Find new jobs</button>
      </div>
      <p role="status" className="muted">{note}</p>
      <View state={jobs}>
        {(all) => {
          const rows = all.filter((j) => filter === "all" || j.status === filter);
          if (!rows.length) return <p className="card">No jobs here yet. Press “Find new jobs”.</p>;
          return (
            <ul className="list">
              {rows.map((j) => (
                <li key={j.job_id} className="card" data-testid="job-card" data-status={j.status}>
                  <div>
                    <Link to={`/jobs/${j.job_id}`}><strong>{j.title}</strong></Link>
                    <p>
                      <Badge tone={j.status === "awaiting_approval" ? "good" : ""}>{j.status.replace("_", " ")}</Badge>
                      {j.action && <Badge>recommend {j.action}</Badge>}
                      <Badge tone={riskTone(j.risk)}>risk {pct(j.risk)}</Badge>
                      <Badge>fit {pct(j.fit)}</Badge>
                      {j.flags?.includes("prompt_injection") && <Badge tone="bad">injected text ignored</Badge>}
                    </p>
                    <p className="muted">Budget ${j.budget} · {j.price ? `suggested $${j.price} · ` : ""}{j.connects} Connects</p>
                  </div>
                  <div className="actions">
                    {j.status === "awaiting_approval" && <Link className="button" to={`/studio/${j.job_id}`}>Review draft</Link>}
                    {!["submitted", "skipped"].includes(j.status) && <button className="secondary" onClick={() => skip(j.job_id)}>Skip</button>}
                  </div>
                </li>
              ))}
            </ul>
          );
        }}
      </View>
    </>
  );
}
