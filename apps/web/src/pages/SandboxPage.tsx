import { useState } from "react";

interface SandboxPageProps {
  apiFetch: (path: string, opts?: RequestInit) => Promise<any>;
}

export function SandboxPage({ apiFetch }: SandboxPageProps) {
  const [code, setCode] = useState("def add(a, b):\n    return a + b\n\nprint(add(2, 3))");
  const [language, setLanguage] = useState("python");
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<any>(null);

  const run = async () => {
    setRunning(true);
    setResult(null);
    try {
      const r = await apiFetch("/v1/sandbox/run", {
        method: "POST",
        body: JSON.stringify({
          code,
          language,
          test_cases: [{ expected_output: "5", description: "2+3=5" }],
        }),
      });
      setResult(r);
    } catch (err: any) {
      setResult({ error: err.message, passed: false });
    } finally {
      setRunning(false);
    }
  };

  return (
    <>
      <div className="page-header">
        <h2>Code Lab</h2>
        <p>Write and test code in an isolated sandbox</p>
      </div>
      <div className="page-body">
        <div style={{ display: "flex", gap: 8, marginBottom: 16 }}>
          <select value={language} onChange={(e) => setLanguage(e.target.value)}
            style={{
              padding: "8px 12px", borderRadius: 6, background: "var(--bg-secondary)",
              color: "var(--text-primary)", border: "1px solid var(--border)", fontSize: 14,
            }}>
            <option value="python">Python</option>
            <option value="javascript">JavaScript</option>
          </select>
          <button className="btn btn-primary" onClick={run} disabled={running}>
            {running ? "Running..." : "Run Code"}
          </button>
        </div>

        <textarea
          value={code}
          onChange={(e) => setCode(e.target.value)}
          spellCheck={false}
          style={{
            width: "100%", minHeight: 300, padding: 20, fontFamily: "'Cascadia Code', 'Fira Code', monospace",
            fontSize: 14, lineHeight: 1.7, background: "var(--bg-secondary)", color: "var(--text-primary)",
            border: "1px solid var(--border)", borderRadius: "var(--radius-lg)", resize: "vertical", outline: "none",
            tabSize: 4,
          }}
        />

        {result && (
          <div className="card" style={{ marginTop: 16 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
              <div className="card-title" style={{ margin: 0 }}>Result</div>
              <span className={`badge ${result.passed ? "badge-ok" : "badge-error"}`}>
                {result.passed ? "PASSED" : "FAILED"}
              </span>
            </div>
            {result.stdout && (
              <pre style={{
                padding: 16, background: "var(--bg-primary)", borderRadius: "var(--radius)",
                fontFamily: "monospace", fontSize: 13, overflow: "auto", color: "var(--text-secondary)",
              }}>{result.stdout}</pre>
            )}
            {result.stderr && (
              <pre style={{
                padding: 16, background: "var(--danger-bg)", borderRadius: "var(--radius)",
                fontFamily: "monospace", fontSize: 13, marginTop: 8, color: "var(--danger)",
              }}>{result.stderr}</pre>
            )}
            {result.duration_ms != null && (
              <div style={{ fontSize: 12, color: "var(--text-muted)", marginTop: 8 }}>
                Executed in {result.duration_ms}ms
              </div>
            )}
            {result.test_results?.length > 0 && (
              <div style={{ marginTop: 12 }}>
                {result.test_results.map((t: any, i: number) => (
                  <div key={i} style={{
                    display: "flex", justifyContent: "space-between", padding: "6px 0",
                    borderTop: "1px solid var(--border)", fontSize: 13,
                  }}>
                    <span>{t.description || `Test ${t.test}`}</span>
                    <span style={{ color: t.passed ? "var(--success)" : "var(--danger)", fontWeight: 600 }}>
                      {t.passed ? "PASS" : "FAIL"}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </>
  );
}
