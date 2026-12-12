import { useState } from "react";
import { Check, Copy, Crown, Play } from "lucide-react";
import { formatLakhs } from "../utils/currency";

export function WaitingRoom({ roomState, currentUser, connectionStatus, onStartAuction, onLeaveRoom }) {
  const [copied, setCopied] = useState(false);
  const isHost = roomState.host_user_id === currentUser.id;

  function copyCode() {
    navigator.clipboard?.writeText(roomState.code);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  }

  return (
    <div style={{ maxWidth: "880px", margin: "0 auto", display: "grid", gap: "1.25rem" }}>
      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", flexWrap: "wrap", gap: "1rem" }}>
          <div>
            <div className="muted" style={{ fontSize: "0.82rem", fontWeight: 700, textTransform: "uppercase" }}>
              Auction Waiting Room • {connectionStatus}
            </div>
            <h2 style={{ margin: "0.3rem 0 0.75rem 0" }}>Share Room Code to Invite Players</h2>
            <div className="code-box">
              <span>{roomState.code}</span>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={copyCode}
                style={{ padding: "0.45rem 0.65rem" }}
                title="Copy join code"
              >
                {copied ? <Check size={16} color="var(--success)" /> : <Copy size={16} />}
              </button>
            </div>
          </div>

          <div style={{ display: "flex", gap: "0.65rem", flexWrap: "wrap" }}>
            <button type="button" className="btn btn-secondary" onClick={onLeaveRoom}>
              Back to Lobby
            </button>
            {isHost ? (
              <button
                type="button"
                className="btn btn-primary"
                onClick={onStartAuction}
                disabled={connectionStatus !== "connected"}
              >
                <Play size={16} />
                Start Auction
              </button>
            ) : (
              <div className="info-banner">Waiting for host to start the auction...</div>
            )}
          </div>
        </div>

        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            gap: "0.75rem",
            marginTop: "1.25rem",
            paddingTop: "1rem",
            borderTop: "1px solid var(--border)",
            fontSize: "0.88rem",
          }}
        >
          <span className="set-badge">Purse: {formatLakhs(roomState.starting_purse)}</span>
          <span className="set-badge">
            Squad: {roomState.min_squad_size}–{roomState.max_squad_size}
          </span>
          <span className="set-badge">Max Overseas: {roomState.max_overseas}</span>
          <span className="set-badge">Default Timer: {roomState.default_bid_timer}s</span>
          <span className="set-badge">Player Pool: {roomState.total_pending_players}</span>
        </div>
      </div>

      <div className="card">
        <h3 className="card-title">
          Joined Franchises ({roomState.participants.length})
        </h3>
        <div className="participant-grid">
          {roomState.participants.map((p) => (
            <div key={p.id} className="participant-chip">
              <div>
                <div style={{ fontWeight: 700, display: "flex", alignItems: "center", gap: "0.4rem" }}>
                  {p.team_name}
                  {p.user_id === roomState.host_user_id && (
                    <Crown size={14} color="var(--primary)" title="Room Host" />
                  )}
                </div>
                <div className="muted" style={{ fontSize: "0.8rem" }}>
                  @{p.username} • {formatLakhs(p.remaining_purse)}
                </div>
              </div>
              <span
                className={`status-dot ${p.is_connected ? "online" : "offline"}`}
                title={p.is_connected ? "Connected" : "Offline"}
              />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
