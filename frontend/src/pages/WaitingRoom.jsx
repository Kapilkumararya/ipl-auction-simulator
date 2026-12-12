import { useState } from "react";
import { ArrowLeft, Check, Copy, Crown, Play, WifiOff } from "lucide-react";
import { Button, StatusBanner } from "../components/ui";
import { formatLakhs } from "../utils/currency";
import { TEAMS, findTeam, teamCode, teamColor } from "../utils/teams";

export function WaitingRoom({ roomState, currentUser, connectionStatus, onStartAuction, onLeaveRoom }) {
  const [copied, setCopied] = useState(false);
  const isHost = roomState.host_user_id === currentUser.id;
  const connected = connectionStatus === "connected";

  async function copyCode() {
    try {
      await navigator.clipboard?.writeText(roomState.code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  }

  // 10 franchise slots: joined teams fill their slot, the rest show as open.
  const byCode = new Map(roomState.participants.map((p) => [teamCode(p.team_name), p]));
  const extra = roomState.participants.filter((p) => !findTeam(p.team_name));
  const host = roomState.participants.find((p) => p.user_id === roomState.host_user_id);
  const joined = roomState.participants.length;

  const slot = (p, code) => {
    if (!p) {
      return (
        <li key={code} className="slot is-open" style={{ "--team": teamColor(code) }}>
          <span className="slot__code">{code}</span>
          <span className="slot__who">Open</span>
        </li>
      );
    }
    const isMe = p.user_id === currentUser.id;
    return (
      <li key={p.id} className="slot" style={{ "--team": teamColor(p.team_name) }}>
        <span className="slot__code">{teamCode(p.team_name)}</span>
        <span className="slot__who">
          @{p.username}
          {isMe && <span className="slot__me"> · you</span>}
        </span>
        <span className="slot__flags">
          {p.user_id === roomState.host_user_id && <Crown size={16} aria-label="Host" />}
          <span
            className={`status-dot ${p.is_connected ? "online" : "offline"}`}
            title={p.is_connected ? "Online" : "Offline"}
          />
          <span className="sr-only">{p.is_connected ? "online" : "offline"}</span>
        </span>
      </li>
    );
  };

  return (
    <div className="waiting">
      {!connected && (
        <StatusBanner tone="warn" icon={WifiOff}>
          {connectionStatus === "connecting" ? "Connecting to the room..." : "Connection lost. Reconnecting..."}
        </StatusBanner>
      )}

      <section className="waiting__hero" aria-labelledby="room-code-label">
        <div>
          <div className="eyebrow" id="room-code-label">
            Room code · share it with friends
          </div>
          <div className="waiting__code-row">
            <span className="waiting__code">{roomState.code}</span>
            <Button variant="ghost" size="md" icon={copied ? Check : Copy} onClick={copyCode}>
              {copied ? "Copied" : "Copy"}
            </Button>
            <span className="sr-only" aria-live="polite">
              {copied ? "Room code copied" : ""}
            </span>
          </div>
        </div>
        <ul className="waiting__rules" aria-label="Room rules">
          <li>
            <span className="eyebrow">Purse</span>
            <strong className="money-inline">{formatLakhs(roomState.starting_purse)}</strong>
          </li>
          <li>
            <span className="eyebrow">Squad</span>
            <strong>
              {roomState.min_squad_size}–{roomState.max_squad_size}
            </strong>
          </li>
          <li>
            <span className="eyebrow">Overseas</span>
            <strong>max {roomState.max_overseas}</strong>
          </li>
          <li>
            <span className="eyebrow">Timer</span>
            <strong>{roomState.default_bid_timer}s</strong>
          </li>
          <li>
            <span className="eyebrow">Players</span>
            <strong>{roomState.total_pending_players ?? "—"}</strong>
          </li>
        </ul>
      </section>

      <section aria-labelledby="slots-title">
        <div className="section-head">
          <h2 id="slots-title" className="section-title">
            Franchises
          </h2>
          <span className="muted tabular">{joined} joined</span>
        </div>
        <ul className="slots">
          {TEAMS.map((t) => slot(byCode.get(t.code), t.code))}
          {extra.map((p) => slot(p, p.id))}
        </ul>
      </section>

      <div className="waiting__actions">
        <Button variant="outline" size="lg" icon={ArrowLeft} onClick={onLeaveRoom}>
          Back to lobby
        </Button>
        {isHost ? (
          <div className="waiting__start">
            <Button variant="live" size="xl" icon={Play} onClick={onStartAuction} disabled={!connected}>
              Start auction
            </Button>
            <span className="waiting__hint">
              {connected
                ? `${joined} ${joined === 1 ? "team" : "teams"} ready. Starting locks the room.`
                : "You can start once you're reconnected."}
            </span>
          </div>
        ) : (
          <div className="waiting__wait" role="status">
            <span className="waiting__pulse" aria-hidden="true" />
            Waiting for {host ? `@${host.username}` : "the host"} to start the auction
          </div>
        )}
      </div>
    </div>
  );
}
