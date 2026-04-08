import { useEffect, useState } from "react";

interface HealthStatus {
  status: string;
  version: string;
  environment: string;
  services: Record<string, { status: string; detail?: string }>;
}

export function App() {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch("/api/health")
      .then((res) => res.json())
      .then(setHealth)
      .catch((err) => setError(err.message));
  }, []);

  return (
    <div style={{ maxWidth: 640, margin: "80px auto", padding: "0 24px" }}>
      <h1 style={{ fontSize: 32, fontWeight: 700, marginBottom: 8 }}>
        ACE
      </h1>
      <p style={{ color: "#94a3b8", marginBottom: 32 }}>
        Adaptive Curriculum Engine
      </p>

      {error && (
        <div style={{ background: "#7f1d1d", padding: 16, borderRadius: 8, marginBottom: 16 }}>
          API unreachable: {error}
        </div>
      )}

      {health && (
        <div style={{ background: "#1e293b", padding: 24, borderRadius: 12 }}>
          <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 16 }}>
            <span style={{ fontWeight: 600 }}>System Status</span>
            <span
              style={{
                color: health.status === "ok" ? "#4ade80" : "#f87171",
                fontWeight: 600,
              }}
            >
              {health.status.toUpperCase()}
            </span>
          </div>

          <div style={{ fontSize: 14, color: "#94a3b8", marginBottom: 16 }}>
            v{health.version} &middot; {health.environment}
          </div>

          {Object.entries(health.services).map(([name, svc]) => (
            <div
              key={name}
              style={{
                display: "flex",
                justifyContent: "space-between",
                padding: "8px 0",
                borderTop: "1px solid #334155",
              }}
            >
              <span>{name}</span>
              <span style={{ color: svc.status === "ok" ? "#4ade80" : "#fbbf24" }}>
                {svc.status}
              </span>
            </div>
          ))}
        </div>
      )}

      {!health && !error && (
        <p style={{ color: "#64748b" }}>Connecting to API...</p>
      )}
    </div>
  );
}
