interface ResultViewProps {
  score: number;
  passed: boolean;
  feedback: string;
  nextAction: { type: string; unit_id?: string | null };
  onContinue: () => void;
}

export function ResultView({ score, passed, feedback, nextAction, onContinue }: ResultViewProps) {
  const pct = Math.round(score * 100);

  return (
    <div style={{ maxWidth: 500, margin: "60px auto", padding: "0 24px", textAlign: "center" }}>
      {/* Score circle */}
      <div
        style={{
          width: 120,
          height: 120,
          borderRadius: "50%",
          border: `4px solid ${passed ? "#4ade80" : "#f87171"}`,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          margin: "0 auto 24px",
        }}
      >
        <span style={{ fontSize: 36, fontWeight: 700, color: passed ? "#4ade80" : "#f87171" }}>
          {pct}%
        </span>
      </div>

      {/* Badge */}
      <div
        style={{
          display: "inline-block",
          padding: "4px 16px",
          borderRadius: 20,
          background: passed ? "#14532d" : "#7f1d1d",
          color: passed ? "#4ade80" : "#fca5a5",
          fontWeight: 600,
          fontSize: 14,
          marginBottom: 16,
        }}
      >
        {passed ? "PASSED" : "NEEDS REVIEW"}
      </div>

      {/* Feedback */}
      <p style={{ color: "#cbd5e1", lineHeight: 1.6, marginBottom: 32 }}>
        {feedback}
      </p>

      {/* Next action */}
      <button
        onClick={onContinue}
        style={{
          padding: "12px 32px",
          borderRadius: 8,
          border: "none",
          background: "#3b82f6",
          color: "#fff",
          fontSize: 16,
          fontWeight: 600,
          cursor: "pointer",
        }}
      >
        {nextAction.type === "NEXT_UNIT"
          ? "Continue to Next Unit"
          : nextAction.type === "REMEDIATION"
          ? "Review Material"
          : "Complete Curriculum"}
      </button>
    </div>
  );
}
