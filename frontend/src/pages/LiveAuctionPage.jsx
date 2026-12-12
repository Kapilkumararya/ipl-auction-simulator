import { useState } from "react";
import { Crown, Gavel, Globe, Pause, Play, SkipForward, Trophy, Users } from "lucide-react";
import { formatLakhs } from "../utils/currency";

export function LiveAuctionPage({
  roomState,
  currentUser,
  connectionStatus,
  bidLog,
  errorMsg,
  clearError,
  bannerMsg,
  onPlaceBid,
  onPassPlayer,
  onTogglePause,
  onGoToMyTeams,
  onLeaveRoom,
}) {
  const [expandedTeamId, setExpandedTeamId] = useState(null);

  const myParticipant = roomState.participants.find((p) => p.user_id === currentUser.id);
  const isHost = roomState.host_user_id === currentUser.id;
  const player = roomState.current_player;
  const requiredNextBid = roomState.required_next_bid;

  const isPaused = roomState.status === "PAUSED";
  const isCompleted = roomState.status === "COMPLETED";

  const isHighestBidder =
    myParticipant && roomState.highest_bidder_participant_id === myParticipant.id;
  const hasPassed =
    myParticipant && roomState.passed_participant_ids.includes(myParticipant.id);

  let bidDisabledReason = null;
  if (connectionStatus !== "connected") {
    bidDisabledReason = "Reconnecting...";
  } else if (isPaused) {
    bidDisabledReason = "Auction is paused";
  } else if (!player || requiredNextBid == null) {
    bidDisabledReason = "Waiting for next player";
  } else if (!myParticipant) {
    bidDisabledReason = "Spectating";
  } else if (isHighestBidder) {
    bidDisabledReason = "You are the highest bidder";
  } else if (hasPassed) {
    bidDisabledReason = "You passed on this player";
  } else if (myParticipant.players_bought_count >= roomState.max_squad_size) {
    bidDisabledReason = "Max squad size reached";
  } else if (player.is_overseas && myParticipant.overseas_bought_count >= roomState.max_overseas) {
    bidDisabledReason = "Overseas cap reached";
  } else if (requiredNextBid > myParticipant.max_allowed_bid) {
    bidDisabledReason = `Exceeds max allowed bid (${formatLakhs(myParticipant.max_allowed_bid)})`;
  }

  const passDisabled =
    connectionStatus !== "connected" ||
    isPaused ||
    !player ||
    !myParticipant ||
    isHighestBidder ||
    hasPassed;

  const timerPct =
    roomState.timer_duration > 0
      ? Math.max(0, Math.min(100, (roomState.timer_remaining / roomState.timer_duration) * 100))
      : 0;
  const timerColor =
    roomState.timer_remaining <= 4
      ? "var(--danger)"
      : roomState.timer_remaining <= 8
      ? "var(--warning)"
      : "var(--success)";

  if (isCompleted) {
    return (
      <div style={{ maxWidth: "900px", margin: "0 auto", display: "grid", gap: "1.25rem" }}>
        <div className="card" style={{ textAlign: "center", padding: "2rem" }}>
          <Trophy size={42} color="var(--primary)" style={{ marginBottom: "0.75rem" }} />
          <h2 style={{ margin: "0 0 0.4rem 0" }}>Auction Completed!</h2>
          <p className="muted" style={{ marginTop: 0 }}>
            Room <span className="mono">{roomState.code}</span> has finished all sets. Every squad has
            been permanently saved to your profile.
          </p>
          <div style={{ display: "flex", justifyContent: "center", gap: "0.75rem", marginTop: "1.2rem" }}>
            <button type="button" className="btn btn-primary" onClick={onGoToMyTeams}>
              <Trophy size={16} />
              View My Teams
            </button>
            <button type="button" className="btn btn-secondary" onClick={onLeaveRoom}>
              Back to Lobby
            </button>
          </div>
        </div>

        <div className="card">
          <h3 className="card-title">Final Franchise Standings</h3>
          <div style={{ display: "grid", gap: "0.75rem", marginTop: "0.85rem" }}>
            {roomState.participants.map((p) => (
              <div key={p.id} className="team-row">
                <div style={{ display: "flex", justifyContent: "space-between", fontWeight: 700 }}>
                  <span>
                    {p.team_name} <span className="muted">(@{p.username})</span>
                  </span>
                  <span className="mono" style={{ color: "var(--primary)" }}>
                    Spent {formatLakhs(roomState.starting_purse - p.remaining_purse)} • Left{" "}
                    {formatLakhs(p.remaining_purse)}
                  </span>
                </div>
                <div className="muted" style={{ fontSize: "0.85rem", marginTop: "0.35rem" }}>
                  {p.players_bought_count} players ({p.overseas_bought_count} overseas):{" "}
                  {p.bought_players.length > 0
                    ? p.bought_players.map((bp) => `${bp.name} (${formatLakhs(bp.sold_price)})`).join(", ")
                    : "No players bought"}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    );
  }

  return (
    <div>
      <div className="auction-header-bar">
        <div style={{ display: "flex", alignItems: "center", gap: "0.75rem", flexWrap: "wrap" }}>
          <span className="set-badge">
            Set {roomState.current_set_order ?? "—"}: {roomState.current_set_name ?? "Loading"}
          </span>
          <span className="muted" style={{ fontSize: "0.88rem" }}>
            Room <strong className="mono">{roomState.code}</strong> •{" "}
            {roomState.remaining_players_in_set} left in set •{" "}
            <span
              style={{
                color: connectionStatus === "connected" ? "var(--success)" : "var(--warning)",
                fontWeight: 600,
              }}
            >
              {connectionStatus}
            </span>
          </span>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: "0.6rem" }}>
          {isHost && (
            <button type="button" className="btn btn-secondary" onClick={onTogglePause}>
              {isPaused ? <Play size={16} /> : <Pause size={16} />}
              {isPaused ? "Resume Auction" : "Pause Auction"}
            </button>
          )}
          <button type="button" className="btn btn-secondary" onClick={onLeaveRoom}>
            Leave View
          </button>
        </div>
      </div>

      {bannerMsg && (
        <div className="info-banner" style={{ marginBottom: "1rem" }}>
          {bannerMsg}
        </div>
      )}

      {errorMsg && (
        <div
          className="error-banner"
          style={{
            marginBottom: "1rem",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
          }}
        >
          <span>{errorMsg}</span>
          <button
            type="button"
            className="btn btn-secondary"
            style={{ padding: "0.25rem 0.6rem", fontSize: "0.8rem" }}
            onClick={clearError}
          >
            Dismiss
          </button>
        </div>
      )}

      <div className="auction-layout">
        {/* Main Bidding Stage */}
        <div style={{ display: "grid", gap: "1rem" }}>
          <div className="card">
            {player ? (
              <>
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "flex-start",
                    gap: "1rem",
                    flexWrap: "wrap",
                  }}
                >
                  <div>
                    <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: "0.45rem" }}>
                      <span className={`role-badge role-${player.role}`}>{player.role}</span>
                      {player.ovr != null && (
                        <span
                          className="role-badge"
                          style={{
                            background: "rgba(245, 158, 11, 0.18)",
                            color: "#fcd34d",
                          }}
                        >
                          OVR {player.ovr}
                        </span>
                      )}
                      {player.batting_position && (
                        <span
                          className="role-badge"
                          style={{
                            background: "rgba(56, 189, 248, 0.14)",
                            color: "#bae6fd",
                            textTransform: "capitalize",
                          }}
                        >
                          {player.batting_position}
                        </span>
                      )}
                      <span
                        className="role-badge"
                        style={{
                          background: player.is_overseas
                            ? "rgba(244, 63, 94, 0.16)"
                            : "rgba(148, 163, 184, 0.16)",
                          color: player.is_overseas ? "#fda4af" : "#cbd5e1",
                        }}
                      >
                        <Globe size={12} style={{ marginRight: "0.3rem" }} />
                        {player.country} {player.is_overseas ? "(OS)" : "(IND)"}
                      </span>
                    </div>
                    <h1 style={{ margin: "0 0 0.25rem 0", fontSize: "1.9rem", letterSpacing: "-0.02em" }}>
                      {player.name}
                    </h1>
                    <div className="muted" style={{ fontSize: "0.9rem" }}>
                      Base Price:{" "}
                      <strong className="mono" style={{ color: "var(--text)" }}>
                        {formatLakhs(player.effective_base_price)}
                      </strong>
                      {player.sim_stats && (
                        <span style={{ marginLeft: "0.9rem" }}>
                          Ratings: BAT {player.sim_stats.bat ?? "—"} / BOWL{" "}
                          {player.sim_stats.bowl ?? "—"}
                        </span>
                      )}
                    </div>
                  </div>

                  <div style={{ textAlign: "right" }}>
                    <div className="muted" style={{ fontSize: "0.78rem", textTransform: "uppercase" }}>
                      Timer
                    </div>
                    <div
                      className="mono"
                      style={{ fontSize: "2rem", fontWeight: 800, color: timerColor }}
                    >
                      {roomState.timer_remaining}s
                    </div>
                  </div>
                </div>

                <div className="timer-track" style={{ marginTop: "0.9rem" }}>
                  <div
                    className="timer-fill"
                    style={{ width: `${timerPct}%`, backgroundColor: timerColor }}
                  />
                </div>

                <div className="bid-box">
                  <div>
                    <div className="muted" style={{ fontSize: "0.78rem", textTransform: "uppercase" }}>
                      {roomState.current_bid !== null ? "Current Highest Bid" : "Opening Bid"}
                    </div>
                    <div className="bid-amount-hero">
                      {formatLakhs(roomState.current_bid ?? player.effective_base_price)}
                    </div>
                  </div>
                  <div>
                    <div className="muted" style={{ fontSize: "0.78rem", textTransform: "uppercase" }}>
                      Leading Franchise
                    </div>
                    <div style={{ fontSize: "1.25rem", fontWeight: 700, marginTop: "0.35rem" }}>
                      {roomState.highest_bidder_team_name || "No bids yet"}
                    </div>
                  </div>
                </div>

                <div className="action-bar">
                  <button
                    type="button"
                    className="btn btn-primary"
                    style={{ padding: "0.95rem 1.25rem", fontSize: "1.05rem" }}
                    disabled={Boolean(bidDisabledReason)}
                    onClick={() => onPlaceBid(requiredNextBid)}
                  >
                    <Gavel size={18} />
                    {bidDisabledReason
                      ? bidDisabledReason
                      : `Bid ${formatLakhs(requiredNextBid)}`}
                  </button>

                  <button
                    type="button"
                    className="btn btn-danger"
                    style={{ padding: "0.95rem 1rem", fontSize: "1rem" }}
                    disabled={passDisabled}
                    onClick={onPassPlayer}
                  >
                    <SkipForward size={18} />
                    {hasPassed ? "Passed" : "Pass"}
                  </button>
                </div>
              </>
            ) : (
              <div style={{ padding: "2.5rem 1rem", textAlign: "center" }} className="muted">
                Drawing next player onto the auction block...
              </div>
            )}
          </div>

          {/* Your Franchise Status Bar */}
          {myParticipant && (
            <div className="card">
              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))",
                  gap: "0.85rem",
                }}
              >
                <div>
                  <div className="muted" style={{ fontSize: "0.76rem", textTransform: "uppercase" }}>
                    Your Franchise
                  </div>
                  <div style={{ fontWeight: 700, marginTop: "0.2rem" }}>{myParticipant.team_name}</div>
                </div>
                <div>
                  <div className="muted" style={{ fontSize: "0.76rem", textTransform: "uppercase" }}>
                    Remaining Purse
                  </div>
                  <div className="mono" style={{ fontWeight: 700, color: "var(--primary)", marginTop: "0.2rem" }}>
                    {formatLakhs(myParticipant.remaining_purse)}
                  </div>
                </div>
                <div>
                  <div className="muted" style={{ fontSize: "0.76rem", textTransform: "uppercase" }}>
                    Max Allowed Bid
                  </div>
                  <div className="mono" style={{ fontWeight: 700, color: "var(--accent)", marginTop: "0.2rem" }}>
                    {formatLakhs(myParticipant.max_allowed_bid)}
                  </div>
                </div>
                <div>
                  <div className="muted" style={{ fontSize: "0.76rem", textTransform: "uppercase" }}>
                    Squad / Overseas
                  </div>
                  <div className="mono" style={{ fontWeight: 700, marginTop: "0.2rem" }}>
                    {myParticipant.players_bought_count}/{roomState.max_squad_size} (min{" "}
                    {roomState.min_squad_size}) • OS {myParticipant.overseas_bought_count}/
                    {roomState.max_overseas}
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Right Sidebar: Team Purses/Squads & Live Bid Log */}
        <aside className="sidebar-stack">
          <div className="card">
            <h3 className="card-title" style={{ display: "flex", alignItems: "center", gap: "0.45rem" }}>
              <Users size={18} color="var(--primary)" />
              Franchise Purses & Squads
            </h3>
            <div style={{ display: "grid", gap: "0.6rem", marginTop: "0.75rem" }}>
              {roomState.participants.map((p) => {
                const isLeading = roomState.highest_bidder_participant_id === p.id;
                const expanded = expandedTeamId === p.id;
                return (
                  <div key={p.id} className={`team-row ${isLeading ? "leading" : ""}`}>
                    <div
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                        cursor: "pointer",
                        gap: "0.5rem",
                      }}
                      onClick={() => setExpandedTeamId(expanded ? null : p.id)}
                    >
                      <div style={{ display: "flex", alignItems: "center", gap: "0.4rem", fontWeight: 700 }}>
                        <span className={`status-dot ${p.is_connected ? "online" : "offline"}`} />
                        <span>{p.team_name}</span>
                        {p.user_id === roomState.host_user_id && (
                          <Crown size={13} color="var(--primary)" />
                        )}
                        {p.is_passed && (
                          <span
                            style={{
                              fontSize: "0.7rem",
                              padding: "0.1rem 0.35rem",
                              borderRadius: "4px",
                              background: "rgba(239,68,68,0.18)",
                              color: "#fca5a5",
                            }}
                          >
                            PASS
                          </span>
                        )}
                      </div>
                      <span className="mono" style={{ fontWeight: 700, color: "var(--primary)" }}>
                        {formatLakhs(p.remaining_purse)}
                      </span>
                    </div>

                    <div
                      className="muted"
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        fontSize: "0.8rem",
                        marginTop: "0.3rem",
                      }}
                    >
                      <span>
                        Squad: {p.players_bought_count}/{roomState.max_squad_size} • OS:{" "}
                        {p.overseas_bought_count}/{roomState.max_overseas}
                      </span>
                      <span>{expanded ? "Hide squad ▲" : "View squad ▼"}</span>
                    </div>

                    {expanded && (
                      <div
                        style={{
                          marginTop: "0.6rem",
                          paddingTop: "0.5rem",
                          borderTop: "1px solid var(--border)",
                          fontSize: "0.82rem",
                          display: "grid",
                          gap: "0.25rem",
                        }}
                      >
                        {p.bought_players.length === 0 ? (
                          <span className="muted">No players bought yet</span>
                        ) : (
                          p.bought_players.map((bp) => (
                            <div
                              key={bp.room_player_id}
                              style={{ display: "flex", justifyContent: "space-between" }}
                            >
                              <span>
                                {bp.name} ({bp.role})
                              </span>
                              <span className="mono">{formatLakhs(bp.sold_price)}</span>
                            </div>
                          ))
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>

          <div className="card">
            <h3 className="card-title">Live Bid Log</h3>
            <div className="bid-log" style={{ marginTop: "0.65rem" }}>
              {bidLog.length === 0 ? (
                <div className="muted">Auction events will appear here in real time.</div>
              ) : (
                bidLog.map((item) => (
                  <div key={item.id} className="bid-log-item">
                    <span className="muted mono" style={{ fontSize: "0.74rem", marginRight: "0.45rem" }}>
                      {item.at}
                    </span>
                    <span>{item.text}</span>
                  </div>
                ))
              )}
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}
