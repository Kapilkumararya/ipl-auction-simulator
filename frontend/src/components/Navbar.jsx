import { Gavel, LogOut, Shield, Trophy, Users } from "lucide-react";

export function Navbar({
  user,
  activeView,
  activeRoomCode,
  onNavigate,
  onLogout,
}) {
  return (
    <header className="navbar">
      <div className="brand">
        <div className="brand-icon">
          <Gavel size={18} />
        </div>
        <span>IPL Auction Simulator</span>
      </div>

      {user && (
        <nav className="nav-links" aria-label="Main navigation">
          <button
            type="button"
            className={`nav-btn ${activeView === "lobby" ? "active" : ""}`}
            onClick={() => onNavigate("lobby")}
          >
            <Users size={16} />
            Lobby
          </button>

          {activeRoomCode && (
            <button
              type="button"
              className={`nav-btn ${activeView === "room" ? "active" : ""}`}
              onClick={() => onNavigate("room")}
            >
              <Gavel size={16} />
              Room <span className="mono">{activeRoomCode}</span>
            </button>
          )}

          <button
            type="button"
            className={`nav-btn ${activeView === "teams" ? "active" : ""}`}
            onClick={() => onNavigate("teams")}
          >
            <Trophy size={16} />
            My Teams
          </button>

          <button
            type="button"
            className="nav-btn"
            disabled
            title="Match Simulator will arrive in v2 using your saved squads"
          >
            <Shield size={16} />
            Match Simulator
            <span className="coming-soon-pill">Coming Soon</span>
          </button>
        </nav>
      )}

      {user && (
        <div className="nav-user">
          <span className="muted" style={{ fontSize: "0.88rem" }}>
            Signed in as <strong style={{ color: "var(--text)" }}>{user.username}</strong>
          </span>
          <button type="button" className="btn btn-secondary" onClick={onLogout}>
            <LogOut size={15} />
            Logout
          </button>
        </div>
      )}
    </header>
  );
}
