import { Link, useParams } from "react-router-dom";
import { Badge, pct, riskTone, useLoad, View } from "../components/common";
import type { JobData } from "../components/types";
import { api, unwrap } from "../lib/api/client";

export default function JobDetail() {
  const { id = "" } = useParams();
  const state = useLoad(() => unwrap(api.GET("/api/jobs/{job_id}", { params: { path: { job_id: id } } })), [id]);
  return (
    <View state={state}>
      {(row) => {
        const d = row.data as unknown as JobData;
        const titles = new Map((d.evidence ?? []).map((e) => [e.id, e.title]));
        return (
          <>
            <h1>{d.job.title}</h1>
            <p>
              <Badge>{row.status.replace("_", " ")}</Badge>
              <Link to={`/runs/${id}`}>Agent run</Link>{" · "}
              {d.draft && <Link to={`/studio/${id}`}>Proposal studio</Link>}
            </p>
            {d.error && <p className="error">{d.error}</p>}
            <section className="card"><h2>Post</h2><p>{d.job.description}</p></section>
            {d.decision && (
              <section className="card"><h2>Decision: {d.decision.action}</h2><ul>{d.decision.reasons.map((r) => <li key={r}>{r}</li>)}</ul></section>
            )}
            {d.job_spec && (
              <section className="card">
                <h2>Job specification</h2>
                <p>{d.job_spec.required_skills.map((s) => <Badge key={s}>{s}</Badge>)}</p>
              </section>
            )}
            {d.risk_report && (
              <section className="card">
                <h2>Risk <Badge tone={riskTone(d.risk_report.score)}>{pct(d.risk_report.score)}</Badge></h2>
                <p>{d.risk_report.explanation}</p>
              </section>
            )}
            {d.fit_report && (
              <section className="card">
                <h2>Requirement to evidence (fit {pct(d.fit_report.score)})</h2>
                <div className="scroll">
                  <table>
                    <thead><tr><th>Requirement</th><th>Portfolio items that support it</th></tr></thead>
                    <tbody>
                      {d.fit_report.matrix.map((m) => (
                        <tr key={m.requirement}>
                          <td>{m.requirement}</td>
                          <td>{m.evidence_ids.length ? m.evidence_ids.map((e) => titles.get(e) ?? e).join(", ") : <em>no evidence</em>}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            )}
            {d.price_quote && (
              <section className="card">
                <h2>Price ${d.price_quote.amount}</h2>
                <p>{d.price_quote.rationale} Band ${d.price_quote.low} to ${d.price_quote.high}.</p>
              </section>
            )}
          </>
        );
      }}
    </View>
  );
}
