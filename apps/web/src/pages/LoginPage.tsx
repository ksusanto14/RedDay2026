import { useState } from "react";

interface LoginPageProps {
  onLogin: (email: string, password: string) => Promise<any>;
  onRegister: (email: string, password: string, name: string) => Promise<any>;
}

export function LoginPage({ onLogin, onRegister }: LoginPageProps) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      if (mode === "login") {
        await onLogin(email, password);
      } else {
        await onRegister(email, password, name);
      }
    } catch (err: any) {
      setError(err.message || "Something went wrong");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{
      minHeight: "100vh", display: "flex", alignItems: "center", justifyContent: "center",
      background: "var(--bg-primary)",
    }}>
      <div style={{ width: 400, padding: 40 }}>
        <div style={{ textAlign: "center", marginBottom: 40 }}>
          <h1 style={{
            fontSize: 42, fontWeight: 800, letterSpacing: -1,
            background: "linear-gradient(135deg, #3b82f6, #8b5cf6)",
            WebkitBackgroundClip: "text", WebkitTextFillColor: "transparent",
          }}>ACE</h1>
          <p style={{ color: "var(--text-muted)", fontSize: 14, marginTop: 4 }}>
            Adaptive Curriculum Engine
          </p>
        </div>

        <div className="card" style={{ padding: 28 }}>
          <div style={{ display: "flex", marginBottom: 24, borderRadius: 6, overflow: "hidden", border: "1px solid var(--border)" }}>
            <button
              onClick={() => setMode("login")}
              style={{
                flex: 1, padding: "10px 0", border: "none", cursor: "pointer", fontWeight: 600, fontSize: 14,
                background: mode === "login" ? "var(--accent)" : "transparent",
                color: mode === "login" ? "#fff" : "var(--text-secondary)",
              }}
            >Sign In</button>
            <button
              onClick={() => setMode("register")}
              style={{
                flex: 1, padding: "10px 0", border: "none", cursor: "pointer", fontWeight: 600, fontSize: 14,
                background: mode === "register" ? "var(--accent)" : "transparent",
                color: mode === "register" ? "#fff" : "var(--text-secondary)",
              }}
            >Create Account</button>
          </div>

          <form onSubmit={handleSubmit}>
            {mode === "register" && (
              <input
                type="text" placeholder="Full Name" value={name}
                onChange={(e) => setName(e.target.value)} required
                style={inputStyle}
              />
            )}
            <input
              type="email" placeholder="Email" value={email}
              onChange={(e) => setEmail(e.target.value)} required
              style={inputStyle}
            />
            <input
              type="password" placeholder="Password" value={password}
              onChange={(e) => setPassword(e.target.value)} required minLength={8}
              style={inputStyle}
            />

            {error && (
              <div style={{ background: "var(--danger-bg)", color: "var(--danger)", padding: "8px 12px", borderRadius: 6, fontSize: 13, marginBottom: 12 }}>
                {error}
              </div>
            )}

            <button type="submit" className="btn btn-primary" disabled={loading}
              style={{ width: "100%", justifyContent: "center", padding: "12px 0", fontSize: 15 }}>
              {loading ? "..." : mode === "login" ? "Sign In" : "Create Account"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}

const inputStyle: React.CSSProperties = {
  width: "100%", padding: "10px 14px", marginBottom: 12, borderRadius: 6,
  border: "1px solid var(--border)", background: "var(--bg-primary)",
  color: "var(--text-primary)", fontSize: 14, outline: "none",
};
