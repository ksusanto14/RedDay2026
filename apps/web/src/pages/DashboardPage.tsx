import { useEffect, useState } from "react";

interface DashboardProps {
  apiFetch: (path: string, opts?: RequestInit) => Promise<any>;
  onNavigate: (page: string) => void;
}

export function DashboardPage({ apiFetch, onNavigate }: DashboardProps) {
  const [health, setHealth] = useState<any>(null);
  const [profile, setProfile] = useState<any>(null);
  const [plan, setPlan] = useState<any>(null);

  useEffect(() => {
    apiFetch("/health").then(setHealth).catch(() => {});
    apiFetch("/v1/profile").then(setProfile).catch(() => {});
  }, [apiFetch]);

  const hasProfile = !!profile;
  const completedUnits = plan?.units?.filter((u: any) => u.status === "mastered").length ?? 0;
  const totalUnits = plan?.total_units ?? 0;
  const progressPct = totalUnits > 0 ? Math.round((completedUnits / totalUnits) * 100) : 0;

  return (
    <>
      <div className="page-header">
        <h2>Dashboard</h2>
        <p>Welcome back. Here is your learning overview.</p>
      </div>
      <div className="page-body">
        {/* Status cards */}
        <div className="card-grid" style={{ marginBottom: 24 }}>
          <div className="card">
            <div className="card-title">System Status</div>
            <div className="card-value" style={{ color: health?.status === "ok" ? "var(--success)" : "var(--warning)" }}>
              {health?.status?.toUpperCase() ?? "..."}
            </div>
            <div className="card-subtitle">v{health?.version ?? "0.1.0"} &middot; {health?.environment ?? ""}</div>
          </div>

          <div className="card">
            <div className="card-title">Learning Progress</div>
            <div className="card-value">{progressPct}%</div>
            <div style={{ marginTop: 8 }}>
              <div className="progress-bar">
                <div className="progress-fill" style={{ width: `${progressPct}%` }} />
              </div>
            </div>
            <div className="card-subtitle">{completedUnits} of {totalUnits} units complete</div>
          </div>

          <div className="card">
            <div className="card-title">Weekly Goal</div>
            <div className="card-value">{profile?.weekly_availability_hours ?? "---"}h</div>
            <div className="card-subtitle">per week target</div>
          </div>

          <div className="card">
            <div className="card-title">Competencies</div>
            <div className="card-value">{profile ? Object.keys(profile.competency_nodes ?? {}).length : "---"}</div>
            <div className="card-subtitle">topics scored</div>
          </div>
        </div>

        {/* Quick actions */}
        <div className="card" style={{ marginBottom: 24 }}>
          <div className="card-title" style={{ marginBottom: 16 }}>Quick Actions</div>
          <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
            {!hasProfile && (
              <button className="btn btn-primary" onClick={() => onNavigate("onboarding")}>
                Start Onboarding
              </button>
            )}
            {hasProfile && (
              <button className="btn btn-primary" onClick={() => onNavigate("curriculum")}>
                View Curriculum
              </button>
            )}
            <button className="btn btn-secondary" onClick={() => onNavigate("sandbox")}>
              Code Lab
            </button>
            <button className="btn btn-ghost" onClick={() => onNavigate("health")}>
              System Health
            </button>
          </div>
        </div>

        {/* Services status */}
        {health && (
          <div className="card">
            <div className="card-title" style={{ marginBottom: 12 }}>Service Health</div>
            <div style={{ display: "flex", gap: 12 }}>
              {Object.entries(health.services).map(([name, svc]: [string, any]) => (
                <div
                  key={name}
                  style={{
                    flex: 1,
                    padding: "12px 16px",
                    borderRadius: "var(--radius)",
                    background: "var(--bg-primary)",
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                  }}
                >
                  <span style={{ fontSize: 14, textTransform: "capitalize" }}>{name}</span>
                  <span className={`badge ${svc.status === "ok" ? "badge-ok" : "badge-warn"}`}>
                    {svc.status}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </>
  );
}
