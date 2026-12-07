import { useLoad, View } from "../components/common";
import { api, unwrap } from "../lib/api/client";

export default function Analytics() {
  const state = useLoad(() => unwrap(api.GET("/api/analytics")));
  return (
    <>
      <h1>Analytics</h1>
      <View state={state}>
        {(a) => (
          <>
            <div className="stats">
              <div className="card"><strong>{a.jobs}</strong><span>jobs analysed</span></div>
              <div className="card"><strong>{a.connects_spent}</strong><span>Connects spent</span></div>
              <div className="card"><strong>{a.p95_seconds.toFixed(1)} s</strong><span>p95 per job</span></div>
              <div className="card"><strong>{Math.round(a.avg_tokens)}</strong><span>tokens per job (cost $0, free tier)</span></div>
            </div>
            <section className="card">
              <h2>Reply and hire rate by category</h2>
              {a.by_category.length ? (
                <table>
                  <thead><tr><th>Category</th><th>Sent</th><th>Replied</th><th>Hired</th></tr></thead>
                  <tbody>
                    {a.by_category.map((c) => <tr key={String(c.category)}><td>{String(c.category)}</td><td>{String(c.sent)}</td><td>{String(c.replied)}</td><td>{String(c.hired)}</td></tr>)}
                  </tbody>
                </table>
              ) : <p>Nothing sent yet.</p>}
            </section>
            <section className="card">
              <h2>Where jobs ended up</h2>
              <ul>{Object.entries(a.funnel).map(([k, v]) => <li key={k}>{k.replace("_", " ")}: {v}</li>)}</ul>
              <h2>Top rejection reasons</h2>
              {a.rejections.length ? <ul>{a.rejections.map((r) => <li key={String(r.reason)}>{String(r.reason)} ({String(r.count)})</li>)}</ul> : <p>None.</p>}
            </section>
          </>
        )}
      </View>
    </>
  );
}
