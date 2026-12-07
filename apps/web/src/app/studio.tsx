import { Link, useParams } from "react-router-dom";
import ApprovalPanel from "../components/ApprovalPanel";
import EvidenceHover from "../components/EvidenceHover";
import { useLoad, View } from "../components/common";
import type { JobData } from "../components/types";
import { api, unwrap } from "../lib/api/client";

export default function Studio() {
  const { id = "" } = useParams();
  const state = useLoad(() => unwrap(api.GET("/api/jobs/{job_id}", { params: { path: { job_id: id } } })), [id]);
  return (
    <View state={state}>
      {(row) => {
        const d = row.data as unknown as JobData;
        return (
          <>
            <h1>Proposal studio</h1>
            <p><Link to={`/jobs/${id}`}>{d.job.title}</Link> · <Link to={`/runs/${id}`}>Agent run</Link></p>
            {!d.draft ? <p className="card">There is no draft for this job.</p>
              : row.status === "awaiting_approval" ? (
                <ApprovalPanel key={d.draft.cover_letter} jobId={id} data={d} onDone={state.reload} />
              ) : (
                <section className="card">
                  <p data-testid="final-status">Status: <strong>{row.status.replace("_", " ")}</strong> {d.outcome?.proposal_id}</p>
                  <EvidenceHover text={d.draft.cover_letter} evidence={d.evidence ?? []} />
                </section>
              )}
          </>
        );
      }}
    </View>
  );
}
