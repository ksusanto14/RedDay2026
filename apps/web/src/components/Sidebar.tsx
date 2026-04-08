interface SidebarProps {
  currentPage: string;
  onNavigate: (page: string) => void;
  userRole: string;
  onLogout: () => void;
}

const learnerNav = [
  { id: "dashboard", icon: "\u25A3", label: "Dashboard" },
  { id: "onboarding", icon: "\u2709", label: "Onboarding" },
  { id: "curriculum", icon: "\u2630", label: "Curriculum" },
  { id: "lessons", icon: "\u2702", label: "Lessons" },
  { id: "sandbox", icon: "\u25B6", label: "Code Lab" },
];

const instructorNav = [
  { id: "review", icon: "\u2714", label: "Review Queue" },
  { id: "analytics", icon: "\u2261", label: "Analytics" },
];

const adminNav = [
  { id: "users", icon: "\u263A", label: "Users" },
  { id: "settings", icon: "\u2699", label: "Settings" },
];

const systemNav = [
  { id: "health", icon: "\u2665", label: "System Health" },
  { id: "export", icon: "\u21E9", label: "Data Export" },
];

export function Sidebar({ currentPage, onNavigate, userRole, onLogout }: SidebarProps) {
  return (
    <div className="sidebar">
      <div className="sidebar-brand">
        <h1>ACE</h1>
        <p>Adaptive Curriculum Engine</p>
      </div>

      <nav className="sidebar-nav">
        <div className="nav-section">
          <div className="nav-section-title">Learn</div>
          {learnerNav.map((item) => (
            <button
              key={item.id}
              className={`nav-item ${currentPage === item.id ? "active" : ""}`}
              onClick={() => onNavigate(item.id)}
            >
              <span className="nav-icon">{item.icon}</span>
              {item.label}
            </button>
          ))}
        </div>

        {(userRole === "instructor" || userRole === "admin") && (
          <div className="nav-section">
            <div className="nav-section-title">Instructor</div>
            {instructorNav.map((item) => (
              <button
                key={item.id}
                className={`nav-item ${currentPage === item.id ? "active" : ""}`}
                onClick={() => onNavigate(item.id)}
              >
                <span className="nav-icon">{item.icon}</span>
                {item.label}
              </button>
            ))}
          </div>
        )}

        {userRole === "admin" && (
          <div className="nav-section">
            <div className="nav-section-title">Admin</div>
            {adminNav.map((item) => (
              <button
                key={item.id}
                className={`nav-item ${currentPage === item.id ? "active" : ""}`}
                onClick={() => onNavigate(item.id)}
              >
                <span className="nav-icon">{item.icon}</span>
                {item.label}
              </button>
            ))}
          </div>
        )}

        <div className="nav-section">
          <div className="nav-section-title">System</div>
          {systemNav.map((item) => (
            <button
              key={item.id}
              className={`nav-item ${currentPage === item.id ? "active" : ""}`}
              onClick={() => onNavigate(item.id)}
            >
              <span className="nav-icon">{item.icon}</span>
              {item.label}
            </button>
          ))}
        </div>
      </nav>

      <div className="sidebar-footer">
        <button className="nav-item" onClick={onLogout} style={{ color: "#f87171" }}>
          <span className="nav-icon">{"\u2192"}</span>
          Sign Out
        </button>
      </div>
    </div>
  );
}
