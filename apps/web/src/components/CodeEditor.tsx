import { useState } from "react";

interface Hint {
  level: number;
  text: string;
}

interface CodeEditorProps {
  instructions: string;
  starterCode: string;
  language: string;
  hints: Hint[];
  accessToken: string;
  onResult: (result: { passed: boolean; test_results: any[]; stdout: string }) => void;
}

export function CodeEditor({
  instructions, starterCode, language, hints, accessToken, onResult,
}: CodeEditorProps) {
  const [code, setCode] = useState(starterCode);
  const [running, setRunning] = useState(false);
  const [hintsRevealed, setHintsRevealed] = useState(0);
  const [output, setOutput] = useState<string | null>(null);

  const runCode = async () => {
    setRunning(true);
    setOutput(null);
    try {
      const res = await fetch("/api/v1/sandbox/run", {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
        body: JSON.stringify({ code, language, test_cases: [] }),
      });
      const data = await res.json();
      setOutput(data.stdout || data.error || "No output");
      onResult(data);
    } catch {
      setOutput("Error connecting to sandbox");
    } finally {
      setRunning(false);
    }
  };

  const revealHint = () => {
    if (hintsRevealed < hints.length) setHintsRevealed(hintsRevealed + 1);
  };

  return (
    <div style={{ maxWidth: 720, margin: "0 auto", padding: 24 }}>
      {/* Instructions */}
      <div style={{ background: "#1e293b", padding: 16, borderRadius: 8, marginBottom: 16 }}>
        <h3 style={{ fontSize: 16, fontWeight: 600, marginBottom: 8 }}>Instructions</h3>
        <p style={{ color: "#cbd5e1", lineHeight: 1.6, fontSize: 14 }}>{instructions}</p>
      </div>

      {/* Code area */}
      <textarea
        value={code}
        onChange={(e) => setCode(e.target.value)}
        spellCheck={false}
        style={{
          width: "100%", minHeight: 250, padding: 16, fontFamily: "monospace",
          fontSize: 14, lineHeight: 1.6, background: "#0f172a", color: "#e2e8f0",
          border: "1px solid #334155", borderRadius: 8, resize: "vertical", outline: "none",
        }}
      />

      {/* Controls */}
      <div style={{ display: "flex", gap: 12, marginTop: 12, alignItems: "center" }}>
        <button
          onClick={runCode}
          disabled={running}
          style={{
            padding: "10px 24px", borderRadius: 8, border: "none",
            background: running ? "#334155" : "#3b82f6", color: "#fff",
            fontWeight: 600, cursor: running ? "not-allowed" : "pointer",
          }}
        >
          {running ? "Running..." : "Run Tests (Ctrl+Enter)"}
        </button>

        {hints.length > 0 && hintsRevealed < hints.length && (
          <button
            onClick={revealHint}
            style={{
              padding: "10px 16px", borderRadius: 8,
              border: "1px solid #475569", background: "transparent",
              color: "#94a3b8", cursor: "pointer",
            }}
          >
            Hint {hintsRevealed + 1}/{hints.length}
          </button>
        )}
      </div>

      {/* Hints */}
      {hintsRevealed > 0 && (
        <div style={{ marginTop: 16 }}>
          {hints.slice(0, hintsRevealed).map((h, i) => (
            <div key={i} style={{
              background: "#1e293b", padding: 12, borderRadius: 8,
              marginBottom: 8, fontSize: 14, color: "#fbbf24", borderLeft: "3px solid #fbbf24",
            }}>
              <strong>Hint {h.level}:</strong> {h.text}
            </div>
          ))}
        </div>
      )}

      {/* Output */}
      {output && (
        <div style={{
          marginTop: 16, padding: 16, background: "#0f172a", borderRadius: 8,
          border: "1px solid #334155", fontFamily: "monospace", fontSize: 13,
          color: "#e2e8f0", whiteSpace: "pre-wrap",
        }}>
          <div style={{ color: "#64748b", fontSize: 12, marginBottom: 8 }}>Output:</div>
          {output}
        </div>
      )}
    </div>
  );
}
