import { useState } from "react";
import { useApi } from "./hooks/useApi.ts";
import { Sidebar } from "./components/Sidebar.tsx";
import { LoginPage } from "./pages/LoginPage.tsx";
import { DashboardPage } from "./pages/DashboardPage.tsx";
import { HealthPage } from "./pages/HealthPage.tsx";
import { SandboxPage } from "./pages/SandboxPage.tsx";
import "./styles.css";

export function App() {
  const { auth, login, register, logout, apiFetch, isLoggedIn } = useApi();
  const [page, setPage] = useState("dashboard");

  if (!isLoggedIn) {
    return <LoginPage onLogin={login} onRegister={register} />;
  }

  const renderPage = () => {
    switch (page) {
      case "dashboard":
        return <DashboardPage apiFetch={apiFetch} onNavigate={setPage} />;
      case "health":
        return <HealthPage apiFetch={apiFetch} />;
      case "sandbox":
        return <SandboxPage apiFetch={apiFetch} />;
      case "onboarding":
        return <PlaceholderPage title="Onboarding Interview" desc="Conversational intake to assess your current knowledge." icon="chat" />;
      case "curriculum":
        return <PlaceholderPage title="My Curriculum" desc="Your personalized learning path with units, schedule, and progress." icon="list" />;
      case "lessons":
        return <PlaceholderPage title="Lessons" desc="Read lessons, take quizzes, and practice exercises." icon="book" />;
      case "review":
        return <PlaceholderPage title="Review Queue" desc="Agent-generated content awaiting your approval." icon="check" />;
      case "analytics":
        return <PlaceholderPage title="Cohort Analytics" desc="Per-unit metrics, pass rates, and learner progress." icon="chart" />;
      case "users":
        return <PlaceholderPage title="User Management" desc="Create, update, and manage users and roles." icon="users" />;
      case "settings":
        return <PlaceholderPage title="Organization Settings" desc="Mastery threshold, auto-approve, stale session days." icon="gear" />;
      case "export":
        return <PlaceholderPage title="Data Export" desc="GDPR data export and learner progress download." icon="download" />;
      default:
        return <DashboardPage apiFetch={apiFetch} onNavigate={setPage} />;
    }
  };

  return (
    <div className="app-layout">
      <Sidebar
        currentPage={page}
        onNavigate={setPage}
        userRole={auth.user?.role ?? "learner"}
        onLogout={logout}
      />
      <main className="main-content">
        {renderPage()}
      </main>
    </div>
  );
}

function PlaceholderPage({ title, desc, icon }: { title: string; desc: string; icon: string }) {
  return (
    <>
      <div className="page-header">
        <h2>{title}</h2>
        <p>{desc}</p>
      </div>
      <div className="page-body">
        <div className="card" style={{ textAlign: "center", padding: 60 }}>
          <div style={{ fontSize: 48, marginBottom: 16, opacity: 0.3 }}>
            {icon === "chat" ? "\u2709" : icon === "list" ? "\u2630" : icon === "book" ? "\u2702"
              : icon === "check" ? "\u2714" : icon === "chart" ? "\u2261" : icon === "users" ? "\u263A"
              : icon === "gear" ? "\u2699" : icon === "download" ? "\u21E9" : "\u25A3"}
          </div>
          <p style={{ color: "var(--text-muted)", fontSize: 15 }}>
            This page connects to the live API endpoints.<br />
            Launch the backend and interact via the Swagger UI.
          </p>
          <div style={{ marginTop: 20 }}>
            <a href="http://127.0.0.1:8000/docs" target="_blank" rel="noreferrer"
              className="btn btn-ghost btn-sm" style={{ textDecoration: "none" }}>
              Open API Docs
            </a>
          </div>
        </div>
      </div>
    </>
  );
}
