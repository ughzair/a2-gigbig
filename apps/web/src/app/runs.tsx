import { Link, useParams } from "react-router-dom";
import RunTimeline from "../components/RunTimeline";

export default function Runs() {
  const { id = "" } = useParams();
  return (
    <>
      <h1>Agent run</h1>
      <p><Link to={`/jobs/${id}`}>Back to the job</Link></p>
      <section className="card"><RunTimeline jobId={id} /></section>
    </>
  );
}
