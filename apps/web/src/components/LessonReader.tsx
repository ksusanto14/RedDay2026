import { useState } from "react";

interface LessonReaderProps {
  unitTitle: string;
  body: string;
  format: string;
  onStartQuiz: () => void;
}

export function LessonReader({ unitTitle, body, format, onStartQuiz }: LessonReaderProps) {
  const [showToc, setShowToc] = useState(true);

  // Extract headings for ToC
  const headings = body
    .split("\n")
    .filter((line) => line.startsWith("## "))
    .map((line) => line.replace(/^##\s+/, ""));

  return (
    <div style={{ maxWidth: 720, margin: "0 auto", padding: "24px" }}>
      {/* Header */}
      <div style={{ marginBottom: 24 }}>
        <span
          style={{
            fontSize: 12,
            color: "#64748b",
            textTransform: "uppercase",
            letterSpacing: 1,
          }}
        >
          {format} lesson
        </span>
        <h1 style={{ fontSize: 28, fontWeight: 700, marginTop: 4 }}>
          {unitTitle}
        </h1>
      </div>

      {/* Table of Contents */}
      {headings.length > 0 && (
        <div
          style={{
            background: "#1e293b",
            borderRadius: 8,
            padding: 16,
            marginBottom: 24,
            cursor: "pointer",
          }}
          onClick={() => setShowToc(!showToc)}
        >
          <div style={{ fontWeight: 600, fontSize: 14, color: "#94a3b8" }}>
            Contents {showToc ? "▾" : "▸"}
          </div>
          {showToc && (
            <ul style={{ margin: "8px 0 0 0", paddingLeft: 20 }}>
              {headings.map((h, i) => (
                <li key={i} style={{ color: "#cbd5e1", fontSize: 14, marginBottom: 4 }}>
                  {h}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {/* Body (simple rendering — full Markdown in production) */}
      <div
        style={{
          lineHeight: 1.8,
          fontSize: 15,
          color: "#e2e8f0",
        }}
      >
        {body.split("\n").map((line, i) => {
          if (line.startsWith("# "))
            return <h1 key={i} style={{ fontSize: 24, fontWeight: 700, margin: "24px 0 8px" }}>{line.slice(2)}</h1>;
          if (line.startsWith("## "))
            return <h2 key={i} style={{ fontSize: 20, fontWeight: 600, margin: "20px 0 8px", color: "#93c5fd" }}>{line.slice(3)}</h2>;
          if (line.startsWith("### "))
            return <h3 key={i} style={{ fontSize: 17, fontWeight: 600, margin: "16px 0 6px" }}>{line.slice(4)}</h3>;
          if (line.startsWith("```"))
            return <div key={i} style={{ fontFamily: "monospace", background: "#0f172a", padding: "2px 8px", borderRadius: 4, fontSize: 13 }}>{line}</div>;
          if (line.startsWith("- "))
            return <li key={i} style={{ marginLeft: 20, marginBottom: 4 }}>{line.slice(2)}</li>;
          if (line.trim() === "")
            return <br key={i} />;
          return <p key={i} style={{ marginBottom: 8 }}>{line}</p>;
        })}
      </div>

      {/* Start Quiz button */}
      <div style={{ marginTop: 32, textAlign: "center" }}>
        <button
          onClick={onStartQuiz}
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
          Take the Quiz
        </button>
      </div>
    </div>
  );
}
