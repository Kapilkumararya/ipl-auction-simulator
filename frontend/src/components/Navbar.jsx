import { Gavel, LogOut, Shield, Trophy, Users } from "lucide-react";

export function Navbar({ user, activeView, activeRoomCode, onNavigate, onLogout }) {
  const tab = (view, Icon, label, extra = null) => (
    <button
      type="button"
      className={`nav-tab ${activeView === view ? "is-active" : ""}`}
      aria-current={activeView === view ? "page" : undefined}
      onClick={() => onNavigate(view)}
    >
      <Icon size={16} aria-hidden="true" />
      <span className="nav-tab__label">{label}</span>
      {extra}
    </button>
  );

  return (
    <header className="nav">
      <div className="nav__brand">
        <span className="nav__mark" aria-hidden="true">
          <Gavel size={18} />
        </span>
        <span className="nav__name">
          IPL Auction <span>Simulator</span>
        </span>
      </div>

      {user && (
        <nav className="nav__tabs" aria-label="Main navigation">
          {tab("lobby", Users, "Lobby")}
          {activeRoomCode &&
            tab("room", Gavel, "Room", <span className="nav-tab__code">{activeRoomCode}</span>)}
          {tab("teams", Trophy, "My Teams")}
          <button
            type="button"
            className="nav-tab"
            disabled={!activeRoomCode}
            title={activeRoomCode ? "Match Sim opens in your room once the auction ends" : "Open a finished auction room to play Match Sim"}
            onClick={() => onNavigate("matchsim")}
          >
            <Shield size={16} aria-hidden="true" />
            <span className="nav-tab__label">Match Sim</span>
          </button>
        </nav>
      )}

      {user && (
        <div className="nav__user">
          <span className="nav__avatar" aria-hidden="true">
            {user.username?.slice(0, 1).toUpperCase()}
          </span>
          <span className="nav__username">{user.username}</span>
          <button type="button" className="nav__logout" onClick={onLogout} aria-label="Log out">
            <LogOut size={16} aria-hidden="true" />
            <span className="nav-tab__label">Log out</span>
          </button>
        </div>
      )}
    </header>
  );
}
