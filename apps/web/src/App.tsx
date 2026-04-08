import { useState, useCallback, useEffect } from "react";
import { useApi } from "./hooks/useApi.ts";
import "./styles.css";

export function App() {
  const { auth, login, register, logout, apiFetch, isLoggedIn } = useApi();
  const [page, setPage] = useState("home");

  if (!isLoggedIn) return <LoginScreen onLogin={login} onRegister={register} />;

  return (
    <>
      <nav className="topnav">
        <span className="topnav-brand" onClick={() => setPage("home")}>ACE</span>
        <div className="topnav-links">
          {["Home", "Learn", "Code", "Status"].map((label) => {
            const id = label.toLowerCase();
            return (
              <button key={id} className={`topnav-link ${page === id ? "active" : ""}`} onClick={() => setPage(id)}>
                {label}
              </button>
            );
          })}
        </div>
        <div className="topnav-right">
          <span className="topnav-user">{auth.user?.display_name}</span>
          <button className="topnav-logout" onClick={logout}>Sign out</button>
        </div>
      </nav>

      {page === "home" && <HomePage apiFetch={apiFetch} onNavigate={setPage} />}
      {page === "learn" && <LearnPage apiFetch={apiFetch} />}
      {page === "code" && <CodePage apiFetch={apiFetch} />}
      {page === "status" && <StatusPage apiFetch={apiFetch} />}
    </>
  );
}

/* ═══════════════════════════════════════════════════════════════════════════ */
/*  LOGIN                                                                     */
/* ═══════════════════════════════════════════════════════════════════════════ */

function LoginScreen({ onLogin, onRegister }: { onLogin: any; onRegister: any }) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      mode === "login" ? await onLogin(email, password) : await onRegister(email, password, name);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="login-wrap">
      <div className="login-box">
        <div className="login-logo">
          <h1>ACE</h1>
          <p>Adaptive Curriculum Engine</p>
        </div>
        <div className="card" style={{ padding: 28 }}>
          <div className="tab-bar">
            <button className={mode === "login" ? "active" : ""} onClick={() => setMode("login")}>Sign In</button>
            <button className={mode === "register" ? "active" : ""} onClick={() => setMode("register")}>New Account</button>
          </div>
          <form onSubmit={submit}>
            {mode === "register" && <input className="input" placeholder="Full name" value={name} onChange={(e) => setName(e.target.value)} required />}
            <input className="input" type="email" placeholder="Email" value={email} onChange={(e) => setEmail(e.target.value)} required />
            <input className="input" type="password" placeholder="Password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={8} />
            {error && <div className="error-msg">{error}</div>}
            <button className="btn btn-accent" disabled={loading} style={{ width: "100%", marginTop: 4 }}>
              {loading ? "Please wait..." : mode === "login" ? "Sign In" : "Create Account"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}

/* ═══════════════════════════════════════════════════════════════════════════ */
/*  HOME                                                                      */
/* ═══════════════════════════════════════════════════════════════════════════ */

function HomePage({ apiFetch, onNavigate }: { apiFetch: any; onNavigate: (p: string) => void }) {
  const [health, setHealth] = useState<any>(null);
  const [profile, setProfile] = useState<any>(null);

  useEffect(() => {
    apiFetch("/health").then(setHealth).catch(() => {});
    apiFetch("/v1/profile").then(setProfile).catch(() => {});
  }, [apiFetch]);

  const competencies = profile ? Object.keys(profile.competency_nodes ?? {}).length : 0;

  return (
    <div className="page">
      <h1 className="page-title">Welcome back</h1>
      <p className="page-sub">Pick up where you left off or start something new.</p>

      <div className="stat-row">
        <div className="card">
          <div className="card-label">Status</div>
          <div className="card-big" style={{ color: health?.status === "ok" ? "var(--green)" : "var(--yellow)" }}>
            {health ? (health.status === "ok" ? "Online" : "Degraded") : "..."}
          </div>
        </div>
        <div className="card">
          <div className="card-label">Weekly Goal</div>
          <div className="card-big">{profile?.weekly_availability_hours ?? "--"}h</div>
        </div>
        <div className="card">
          <div className="card-label">Topics Scored</div>
          <div className="card-big">{competencies || "--"}</div>
        </div>
      </div>

      <div className="card">
        <p style={{ fontSize: 15, marginBottom: 16, color: "var(--text-dim)" }}>
          {profile
            ? "Your profile is ready. Generate a curriculum or jump into a lesson."
            : "Get started by creating your learner profile."}
        </p>
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <button className="btn btn-accent" onClick={() => onNavigate("learn")}>
            {profile ? "Go to Curriculum" : "Start Onboarding"}
          </button>
          <button className="btn btn-ghost" onClick={() => onNavigate("code")}>
            Code Lab
          </button>
        </div>
      </div>
    </div>
  );
}

/* ═══════════════════════════════════════════════════════════════════════════ */
/*  LEARN                                                                     */
/* ═══════════════════════════════════════════════════════════════════════════ */

function LearnPage({ apiFetch }: { apiFetch: any }) {
  const [step, setStep] = useState<"profile" | "plan" | "lesson">("profile");
  const [profile, setProfile] = useState<any>(null);
  const [plan, setPlan] = useState<any>(null);
  const [lesson, setLesson] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    apiFetch("/v1/profile").then((p: any) => { setProfile(p); setStep("plan"); }).catch(() => {});
  }, [apiFetch]);

  const createProfile = async () => {
    setLoading(true);
    try {
      const p = await apiFetch("/v1/profile", {
        method: "POST",
        body: JSON.stringify({
          goals: [{ domain: "data_science", target_role: "ML Engineer" }],
          weekly_availability_hours: 10,
          preferred_formats: ["text", "exercise"],
          competency_nodes: {
            "Python for Data Science": { score: 0.8, confidence: 0.7, evidence: "experienced" },
            "Basic Statistics (Mean, Median, Mode)": { score: 0.6, confidence: 0.5, evidence: "some" },
          },
        }),
      });
      setProfile(p);
      setStep("plan");
    } finally {
      setLoading(false);
    }
  };

  const generatePlan = async () => {
    setLoading(true);
    try {
      const p = await apiFetch("/v1/curriculum/generate", {
        method: "POST",
        body: JSON.stringify({ domain: "data_science" }),
      });
      setPlan(p);
      await apiFetch(`/v1/curriculum/${p.plan_id}/approve`, { method: "POST" });
      setPlan({ ...p, status: "active" });
    } finally {
      setLoading(false);
    }
  };

  const openLesson = async (unitId: string) => {
    setLoading(true);
    try {
      const l = await apiFetch(`/v1/lessons/${unitId}?format=explain`);
      setLesson(l);
      setStep("lesson");
    } finally {
      setLoading(false);
    }
  };

  // ── Profile step ──
  if (!profile && step === "profile") {
    return (
      <div className="page">
        <h1 className="page-title">Get Started</h1>
        <p className="page-sub">We'll create a quick learner profile to personalize your curriculum.</p>
        <div className="card" style={{ textAlign: "center", padding: 40 }}>
          <p style={{ color: "var(--text-dim)", marginBottom: 20 }}>Click below to set up your learning profile.</p>
          <button className="btn btn-accent" onClick={createProfile} disabled={loading}>
            {loading ? "Creating..." : "Create My Profile"}
          </button>
        </div>
      </div>
    );
  }

  // ── Lesson step ──
  if (step === "lesson" && lesson) {
    return (
      <div className="page">
        <button className="btn btn-ghost" onClick={() => setStep("plan")} style={{ marginBottom: 16 }}>
          Back to curriculum
        </button>
        <h1 className="page-title">{lesson.quiz?.questions?.[0]?.prompt?.split("?")[0] || "Lesson"}</h1>
        <div className="card" style={{ lineHeight: 1.8, fontSize: 14.5, whiteSpace: "pre-wrap" }}>
          {lesson.body}
        </div>
        {lesson.quiz && (
          <div className="card" style={{ marginTop: 14 }}>
            <div className="card-label">Quiz ({lesson.quiz.questions.length} questions)</div>
            {lesson.quiz.questions.map((q: any, i: number) => (
              <div key={i} style={{ padding: "10px 0", borderBottom: i < lesson.quiz.questions.length - 1 ? "1px solid var(--border)" : "none" }}>
                <p style={{ fontWeight: 500, marginBottom: 6 }}>{i + 1}. {q.prompt}</p>
                {q.options?.map((o: string, j: number) => (
                  <div key={j} style={{ padding: "3px 0 3px 16px", fontSize: 13, color: "var(--text-dim)" }}>
                    {String.fromCharCode(65 + j)}. {o}
                  </div>
                ))}
              </div>
            ))}
          </div>
        )}
      </div>
    );
  }

  // ── Plan step ──
  return (
    <div className="page">
      <h1 className="page-title">My Curriculum</h1>
      <p className="page-sub">
        {plan ? `${plan.total_units} units across ${plan.total_weeks} weeks` : "Generate a personalized learning plan."}
      </p>

      {!plan && (
        <div className="card" style={{ textAlign: "center", padding: 40 }}>
          <p style={{ color: "var(--text-dim)", marginBottom: 20 }}>Ready to build your curriculum?</p>
          <button className="btn btn-accent" onClick={generatePlan} disabled={loading}>
            {loading ? "Generating..." : "Generate Curriculum"}
          </button>
        </div>
      )}

      {plan && (
        <>
          <div className="card" style={{ marginBottom: 14 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <span style={{ fontSize: 13, color: "var(--text-dim)" }}>{plan.rationale?.slice(0, 120)}</span>
              <span className={`pill ${plan.status === "active" ? "pill-ok" : "pill-err"}`}>
                {plan.status}
              </span>
            </div>
          </div>

          {plan.units?.map((u: any) => (
            <div key={u.id} className="card" style={{ cursor: "pointer", display: "flex", justifyContent: "space-between", alignItems: "center" }}
              onClick={() => openLesson(u.id)}>
              <div>
                <span style={{ color: "var(--text-faint)", fontSize: 13, marginRight: 10 }}>{u.position + 1}.</span>
                <span style={{ fontWeight: 500 }}>{u.title}</span>
              </div>
              <div style={{ display: "flex", gap: 12, alignItems: "center", fontSize: 12, color: "var(--text-faint)" }}>
                <span>{u.estimated_duration_minutes}m</span>
                <span style={{ color: u.difficulty <= 2 ? "var(--green)" : u.difficulty <= 3 ? "var(--yellow)" : "var(--red)" }}>
                  L{u.difficulty}
                </span>
              </div>
            </div>
          ))}
        </>
      )}
    </div>
  );
}

/* ═══════════════════════════════════════════════════════════════════════════ */
/*  CODE LAB                                                                  */
/* ═══════════════════════════════════════════════════════════════════════════ */

function CodePage({ apiFetch }: { apiFetch: any }) {
  const [code, setCode] = useState("def greet(name):\n    return f\"Hello, {name}!\"\n\nprint(greet(\"ACE\"))");
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<any>(null);

  const run = async () => {
    setRunning(true);
    setResult(null);
    try {
      const r = await apiFetch("/v1/sandbox/run", {
        method: "POST",
        body: JSON.stringify({ code, language: "python", test_cases: [] }),
      });
      setResult(r);
    } catch (err: any) {
      setResult({ passed: false, error: err.message });
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="page">
      <h1 className="page-title">Code Lab</h1>
      <p className="page-sub">Write Python and run it instantly.</p>

      <textarea className="code-area" value={code} onChange={(e) => setCode(e.target.value)} spellCheck={false} />

      <div style={{ marginTop: 12, display: "flex", gap: 10, alignItems: "center" }}>
        <button className="btn btn-accent" onClick={run} disabled={running}>
          {running ? "Running..." : "Run"}
        </button>
        {result && (
          <span className={`pill ${result.passed !== false ? "pill-ok" : "pill-err"}`}>
            {result.passed !== false ? "Success" : "Error"}
          </span>
        )}
        {result?.duration_ms != null && (
          <span style={{ fontSize: 12, color: "var(--text-faint)" }}>{result.duration_ms}ms</span>
        )}
      </div>

      {result && (result.stdout || result.stderr || result.error) && (
        <div className="card" style={{ marginTop: 14, fontFamily: "monospace", fontSize: 13, whiteSpace: "pre-wrap", color: result.stderr || result.error ? "var(--red)" : "var(--text-dim)" }}>
          {result.stdout || result.stderr || result.error}
        </div>
      )}
    </div>
  );
}

/* ═══════════════════════════════════════════════════════════════════════════ */
/*  STATUS                                                                    */
/* ═══════════════════════════════════════════════════════════════════════════ */

function StatusPage({ apiFetch }: { apiFetch: any }) {
  const [health, setHealth] = useState<any>(null);

  useEffect(() => {
    apiFetch("/health").then(setHealth).catch(() => {});
  }, [apiFetch]);

  return (
    <div className="page">
      <h1 className="page-title">System Status</h1>
      <p className="page-sub">Live health check of all services.</p>

      {health && (
        <>
          <div className="stat-row">
            <div className="card">
              <div className="card-label">Overall</div>
              <div className="card-big" style={{ color: health.status === "ok" ? "var(--green)" : "var(--red)" }}>
                {health.status === "ok" ? "Healthy" : "Issue"}
              </div>
            </div>
            <div className="card">
              <div className="card-label">Version</div>
              <div className="card-big">{health.version}</div>
            </div>
            <div className="card">
              <div className="card-label">Environment</div>
              <div className="card-big" style={{ fontSize: 22 }}>{health.environment}</div>
            </div>
          </div>

          {Object.entries(health.services).map(([name, svc]: [string, any]) => (
            <div key={name} className="card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <span style={{ textTransform: "capitalize", fontWeight: 500 }}>{name}</span>
              <span className={`pill ${svc.status === "ok" ? "pill-ok" : "pill-err"}`}>{svc.status}</span>
            </div>
          ))}

          <div style={{ marginTop: 20, textAlign: "center" }}>
            <a href="http://127.0.0.1:8000/docs" target="_blank" rel="noreferrer" className="btn btn-ghost">
              Open API Docs
            </a>
          </div>
        </>
      )}
    </div>
  );
}
