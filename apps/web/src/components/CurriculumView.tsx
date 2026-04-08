import { useState } from "react";

interface Unit {
  id: string;
  title: string;
  estimated_duration_minutes: number;
  difficulty: number;
  status: string;
  position: number;
  rationale: string | null;
}

interface CurriculumViewProps {
  planId: string;
  status: string;
  rationale: string;
  units: Unit[];
  totalWeeks: number;
  accessToken: string;
  onApprove: () => void;
  onReject: () => void;
}

const difficultyColors: Record<number, string> = {
  1: "#4ade80",
  2: "#a3e635",
  3: "#facc15",
  4: "#fb923c",
  5: "#f87171",
};

export function CurriculumView({
  planId,
  status,
  rationale,
  units,
  totalWeeks,
  accessToken,
  onApprove,
  onReject,
}: CurriculumViewProps) {
  const [expandedUnit, setExpandedUnit] = useState<string | null>(null);
  const [actionLoading, setActionLoading] = useState(false);

  const totalMinutes = units.reduce((s, u) => s + u.estimated_duration_minutes, 0);
  const totalHours = Math.round(totalMinutes / 60);

  const handleAction = async (action: "approve" | "reject") => {
    setActionLoading(true);
    try {
      await fetch(`/api/v1/curriculum/${planId}/${action}`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${accessToken}`,
          "Content-Type": "application/json",
        },
      });
      action === "approve" ? onApprove() : onReject();
    } finally {
      setActionLoading(false);
    }
  };

  return (
    <div style={{ maxWidth: 700, margin: "40px auto", padding: "0 24px" }}>
      <h2 style={{ fontSize: 24, fontWeight: 700, marginBottom: 8 }}>
        Your Curriculum Plan
      </h2>

      {/* Summary */}
      <div
        style={{
          background: "#1e293b",
          padding: 20,
          borderRadius: 12,
          marginBottom: 24,
        }}
      >
        <p style={{ color: "#94a3b8", lineHeight: 1.6 }}>{rationale}</p>
        <div
          style={{
            display: "flex",
            gap: 24,
            marginTop: 12,
            fontSize: 14,
            color: "#cbd5e1",
          }}
        >
          <span>{units.length} units</span>
          <span>{totalWeeks} weeks</span>
          <span>~{totalHours} hours total</span>
        </div>
      </div>

      {/* Unit list */}
      <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        {units.map((unit) => (
          <div
            key={unit.id}
            style={{
              background: "#1e293b",
              borderRadius: 8,
              padding: "12px 16px",
              cursor: "pointer",
            }}
            onClick={() =>
              setExpandedUnit(expandedUnit === unit.id ? null : unit.id)
            }
          >
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
              }}
            >
              <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                <span style={{ color: "#64748b", fontSize: 13, width: 24 }}>
                  {unit.position + 1}
                </span>
                <span style={{ fontWeight: 500 }}>{unit.title}</span>
              </div>
              <div style={{ display: "flex", gap: 12, fontSize: 13 }}>
                <span style={{ color: "#94a3b8" }}>
                  {unit.estimated_duration_minutes}m
                </span>
                <span
                  style={{
                    color: difficultyColors[unit.difficulty] ?? "#94a3b8",
                    fontWeight: 600,
                  }}
                >
                  L{unit.difficulty}
                </span>
              </div>
            </div>

            {expandedUnit === unit.id && unit.rationale && (
              <div
                style={{
                  marginTop: 8,
                  paddingTop: 8,
                  borderTop: "1px solid #334155",
                  color: "#94a3b8",
                  fontSize: 13,
                  lineHeight: 1.5,
                }}
              >
                {unit.rationale}
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Actions */}
      {status === "draft" && (
        <div
          style={{
            display: "flex",
            gap: 12,
            marginTop: 24,
            justifyContent: "flex-end",
          }}
        >
          <button
            onClick={() => handleAction("reject")}
            disabled={actionLoading}
            style={{
              padding: "10px 24px",
              borderRadius: 8,
              border: "1px solid #475569",
              background: "transparent",
              color: "#94a3b8",
              cursor: "pointer",
            }}
          >
            Regenerate
          </button>
          <button
            onClick={() => handleAction("approve")}
            disabled={actionLoading}
            style={{
              padding: "10px 24px",
              borderRadius: 8,
              border: "none",
              background: "#3b82f6",
              color: "#fff",
              fontWeight: 600,
              cursor: "pointer",
            }}
          >
            Approve &amp; Start Learning
          </button>
        </div>
      )}

      {status === "active" && (
        <div
          style={{
            marginTop: 24,
            padding: 16,
            background: "#14532d",
            borderRadius: 8,
            textAlign: "center",
            color: "#4ade80",
            fontWeight: 600,
          }}
        >
          Curriculum Active
        </div>
      )}
    </div>
  );
}
