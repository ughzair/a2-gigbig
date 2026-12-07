import { Link } from "react-router-dom";
import { useLoad, View } from "../components/common";
import { api, unwrap } from "../lib/api/client";

const COLUMNS = ["drafted", "submitted", "viewed", "replied", "interview", "hired", "lost"];

export default function Pipeline() {
  const state = useLoad(async () => {
    await api.POST("/api/sync");
    return unwrap(api.GET("/api/jobs"));
  }, [], 8000);
  return (
    <>
      <h1>Pipeline</h1>
      <View state={state}>
        {(jobs) => (
          <div className="board">
            {COLUMNS.map((column) => {
              const cards = jobs.filter((j) =>
                column === "drafted" ? j.status === "awaiting_approval"
                : column === "lost" ? j.status === "rejected"
                : j.status === "submitted" && (j.pipeline || "submitted") === column);
              return (
                <section key={column} aria-label={column}>
                  <h2>{column} ({cards.length})</h2>
                  {cards.map((j) => <Link key={j.job_id} className="card" to={`/studio/${j.job_id}`}>{j.title}</Link>)}
                </section>
              );
            })}
          </div>
        )}
      </View>
    </>
  );
}
