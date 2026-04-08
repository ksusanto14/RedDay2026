import { useEffect, useState } from "react";

interface HealthPageProps {
  apiFetch: (path: string) => Promise<any>;
}

export function HealthPage({ apiFetch }: HealthPageProps) {
  const [health, setHealth] = useState<any>(null);
  const [endpoints, setEndpoints] = useState<string[]>([]);
  const [refreshing, setRefreshing] = useState(false);

  const refresh = () => {
    setRefreshing(true);
    apiFetch("/health")
      .then(setHealth)
      .finally(() => setRefreshing(false));

    apiFetch("/openapi.json")
      .then((spec) => {
        const paths = Object.entries(spec.paths).flatMap(([p, methods]: [string, any]) =>
          Object.keys(methods).filter(m => ["get","post","patch","put","delete"].includes(m))
            .map(m => `${m.toUpperCase().padEnd(7)} ${p}`)
        ).sort((a, b) => a.slice(7).localeCompare(b.slice(7)));
        setEndpoints(paths);
      })
      .catch(() => {});
  };

  useEffect(refresh, [apiFetch]);

  return (
    <>
      <div className="page-header">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <div>
            <h2>System Health</h2>
            <p>Real-time service status and API overview</p>
          </div>
          <button className="btn btn-ghost btn-sm" onClick={refresh} disabled={refreshing}>
            {refreshing ? "Refreshing..." : "Refresh"}
          </button>
        </div>
      </div>
      <div className="page-body">
        {health && (
          <>
            <div className="card-grid" style={{ marginBottom: 24 }}>
              <div className="card">
                <div className="card-title">Overall Status</div>
                <div className="card-value" style={{ color: health.status === "ok" ? "var(--success)" : "var(--danger)" }}>
                  {health.status.toUpperCase()}
                </div>
              </div>
              <div className="card">
                <div className="card-title">Version</div>
                <div className="card-value">{health.version}</div>
              </div>
              <div className="card">
                <div className="card-title">Environment</div>
                <div className="card-value" style={{ fontSize: 24 }}>{health.environment}</div>
              </div>
              <div className="card">
                <div className="card-title">API Endpoints</div>
                <div className="card-value">{endpoints.length}</div>
              </div>
            </div>

            <div className="card" style={{ marginBottom: 24 }}>
              <div className="card-title" style={{ marginBottom: 12 }}>Services</div>
              {Object.entries(health.services).map(([name, svc]: [string, any]) => (
                <div key={name} style={{
                  display: "flex", justifyContent: "space-between", alignItems: "center",
                  padding: "10px 0", borderBottom: "1px solid var(--border)",
                }}>
                  <span style={{ textTransform: "capitalize", fontWeight: 500 }}>{name}</span>
                  <span className={`badge ${svc.status === "ok" ? "badge-ok" : "badge-error"}`}>
                    {svc.status}
                  </span>
                </div>
              ))}
            </div>
          </>
        )}

        {endpoints.length > 0 && (
          <div className="card">
            <div className="card-title" style={{ marginBottom: 12 }}>
              API Endpoints ({endpoints.length})
            </div>
            <div style={{
              fontFamily: "monospace", fontSize: 12, lineHeight: 2,
              maxHeight: 400, overflowY: "auto", color: "var(--text-secondary)",
            }}>
              {endpoints.map((ep, i) => {
                const method = ep.slice(0, 7).trim();
                const path = ep.slice(7);
                const color = method === "GET" ? "#4ade80" : method === "POST" ? "#3b82f6"
                  : method === "PATCH" ? "#fbbf24" : method === "DELETE" ? "#f87171" : "#94a3b8";
                return (
                  <div key={i}>
                    <span style={{ color, fontWeight: 700, display: "inline-block", width: 60 }}>{method}</span>
                    <span>{path}</span>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </div>
    </>
  );
}
