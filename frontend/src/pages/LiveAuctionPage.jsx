import { useEffect, useRef, useState } from "react";
import {
  Clock,
  Crown,
  Eye,
  Gavel,
  ListOrdered,
  Globe,
  LogOut,
  Pause,
  Play,
  SkipForward,
  Users,
  Wallet,
  WifiOff,
} from "lucide-react";
import { AuctionStats } from "../components/auction/AuctionStats";
import { BidFeed } from "../components/auction/BidFeed";
import { ResultsView } from "../components/auction/ResultsView";
import { MatchSim } from "../components/matchsim/MatchSim";
import { SoldMoment } from "../components/auction/SoldMoment";
import { TeamsList } from "../components/auction/TeamsList";
import {
  Badge,
  Button,
  CountryChip,
  Drawer,
  MoneyText,
  RoleBadge,
  StatusBanner,
  TeamChip,
  Timer,
  Toast,
} from "../components/ui";
import { formatLakhs } from "../utils/currency";
import { teamColor } from "../utils/teams";

// Matches the server's 2s gap between a result and the next player.
const MOMENT_MS = 2000;
const NEW_LOT_GUARD_MS = 400;

function initials(name) {
  const parts = String(name ?? "").trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "?";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

/** Icon + tone for the existing bidDisabledReason strings. Display only. */
function reasonStyle(reason) {
  if (!reason) return null;
  if (reason.startsWith("Reconnecting")) return { Icon: WifiOff, tone: "warn" };
  if (reason.includes("paused")) return { Icon: Pause, tone: "warn" };
  if (reason.startsWith("Waiting")) return { Icon: Clock, tone: "neutral" };
  if (reason === "Spectating") return { Icon: Eye, tone: "neutral" };
  if (reason.includes("highest bidder")) return { Icon: Crown, tone: "good" };
  if (reason.includes("passed")) return { Icon: SkipForward, tone: "neutral" };
  if (reason.includes("squad")) return { Icon: Users, tone: "warn" };
  if (reason.includes("Overseas")) return { Icon: Globe, tone: "warn" };
  if (reason.includes("max allowed bid")) return { Icon: Wallet, tone: "warn" };
  return { Icon: Clock, tone: "neutral" };
}

function useIsNarrow(query = "(max-width: 767px)") {
  const [narrow, setNarrow] = useState(() => window.matchMedia(query).matches);
  useEffect(() => {
    const mq = window.matchMedia(query);
    const onChange = () => setNarrow(mq.matches);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, [query]);
  return narrow;
}

function isTypingTarget(el) {
  if (!el) return false;
  const tag = el.tagName;
  return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || el.isContentEditable;
}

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
  const [teamsOpen, setTeamsOpen] = useState(false);
  const [statsOpen, setStatsOpen] = useState(false);
  const [moment, setMoment] = useState(null);
  const [announcement, setAnnouncement] = useState("");
  const isNarrow = useIsNarrow();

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

  // ---- Bid eligibility: unchanged from the original page. ----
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
  // ---- end of unchanged logic ----

  // Fire the SOLD / UNSOLD moment from new bidLog entries. The server sends
  // PLAYER_SOLD and the next NEW_PLAYER back to back, so React can batch them
  // into one render: scan every entry added since the last run, and read the
  // player from the log line itself (current_player is already the next lot).
  const seenLogIdRef = useRef(bidLog[0]?.id ?? null);
  const participantsRef = useRef(roomState.participants);
  participantsRef.current = roomState.participants;
  const momentTimerRef = useRef(null);

  useEffect(() => {
    const fresh = [];
    for (const entry of bidLog) {
      if (entry.id === seenLogIdRef.current) break;
      fresh.push(entry);
    }
    if (bidLog[0]) seenLogIdRef.current = bidLog[0].id;

    // Newest first: the most recent SOLD/UNSOLD wins.
    const hit = fresh.find(
      (e) => (e.tone === "sold" && e.text.startsWith("SOLD! ")) || e.tone === "unsold"
    );
    if (!hit) return;

    let next;
    if (hit.tone === "sold") {
      const m = hit.text.match(/^SOLD! (.+) → (.+) for .+$/);
      const playerName = m?.[1] ?? null;
      const teamName = m?.[2] ?? null;
      let price = null;
      const buyer = participantsRef.current.find((p) => p.team_name === teamName);
      if (buyer) {
        const bought = [...buyer.bought_players].reverse().find((bp) => bp.name === playerName);
        if (bought) price = bought.sold_price;
      }
      next = { kind: "sold", playerName, teamName, price };
      setAnnouncement(
        `Sold: ${playerName ?? "player"}${teamName ? ` to ${teamName}` : ""}${
          price != null ? ` for ${formatLakhs(price)}` : ""
        }`
      );
    } else {
      const playerName = hit.text.replace(/^UNSOLD: /, "");
      next = { kind: "unsold", playerName };
      setAnnouncement(`Unsold: ${playerName}`);
    }
    setMoment(next);
    clearTimeout(momentTimerRef.current);
    momentTimerRef.current = setTimeout(() => setMoment(null), MOMENT_MS);
  }, [bidLog]);

  useEffect(() => () => clearTimeout(momentTimerRef.current), []);

  // Each click counts once, and only for the player it was meant for. Extra
  // presses (button or key) on the same player and amount are dropped, and
  // presses in the first moment after a new player appears are ignored, so a
  // burst of clicks can't spill over onto the next player. The eligibility
  // conditions above are unchanged; this only filters repeats.
  const lotId = player?.room_player_id ?? null;
  const lotSeenRef = useRef({ id: null, at: 0 });
  if (lotSeenRef.current.id !== lotId) lotSeenRef.current = { id: lotId, at: Date.now() };
  const sentRef = useRef({ bidKey: null, passLot: null });
  useEffect(() => {
    if (errorMsg) sentRef.current.bidKey = null; // a rejected bid can be retried
  }, [errorMsg]);
  const justArrived = () => Date.now() - lotSeenRef.current.at < NEW_LOT_GUARD_MS;

  function sendBid() {
    if (lotId == null || requiredNextBid == null || justArrived()) return;
    const key = `${lotId}:${requiredNextBid}`;
    if (sentRef.current.bidKey === key) return;
    sentRef.current.bidKey = key;
    onPlaceBid(requiredNextBid);
  }
  function sendPass() {
    if (lotId == null || justArrived() || sentRef.current.passLot === lotId) return;
    sentRef.current.passLot = lotId;
    onPassPlayer();
  }

  // Keyboard: B to bid, P to pass (not while typing or with a dialog open).
  const bidRef = useRef(null);
  bidRef.current = {
    bidDisabledReason,
    passDisabled,
    sendBid,
    sendPass,
    dialogOpen: teamsOpen || statsOpen,
  };
  useEffect(() => {
    function onKey(e) {
      if (e.repeat || e.ctrlKey || e.metaKey || e.altKey) return;
      if (isTypingTarget(e.target)) return;
      const s = bidRef.current;
      if (s.dialogOpen) return;
      const key = e.key.toLowerCase();
      if (key === "b" && !s.bidDisabledReason) {
        e.preventDefault();
        s.sendBid();
      } else if (key === "p" && !s.passDisabled) {
        e.preventDefault();
        s.sendPass();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  if (isCompleted) {
    return (
      <>
        <MatchSim roomCode={roomState.code} />
        <ResultsView roomState={roomState} onGoToMyTeams={onGoToMyTeams} onLeaveRoom={onLeaveRoom} />
        <Toast message={errorMsg} onClose={clearError} />
      </>
    );
  }

  const leaderColor = roomState.highest_bidder_team_name
    ? teamColor(roomState.highest_bidder_team_name)
    : null;
  const reason = reasonStyle(bidDisabledReason);
  const lastResult = bidLog.find((item) => item.tone === "sold" || item.tone === "unsold");
  const timerRemaining = roomState.timer_remaining ?? 0;
  const timerNote =
    player && !isPaused && (timerRemaining === 10 || timerRemaining === 4)
      ? `${timerRemaining} seconds left`
      : "";

  const connLabel =
    connectionStatus === "connected"
      ? "Connected"
      : connectionStatus === "reconnecting"
      ? "Reconnecting"
      : connectionStatus === "connecting"
      ? "Connecting"
      : "Offline";

  return (
    <div className="auction" style={leaderColor ? { "--leader": leaderColor } : undefined}>
      {/* Broadcast strip */}
      <header className="strip">
        <span className={`strip__tag ${isPaused ? "strip__tag--paused" : ""}`}>
          <span className="strip__tag-dot" aria-hidden="true" />
          {isPaused ? "Paused" : "Live"}
        </span>
        <span className="strip__set">
          <span className="strip__set-order">Set {roomState.current_set_order ?? "—"}</span>
          {roomState.current_set_name ?? "Loading"}
        </span>
        <span className="strip__meta">
          <span>
            <strong>{roomState.remaining_players_in_set ?? 0}</strong> left in set
          </span>
          <span>
            Room <strong>{roomState.code}</strong>
          </span>
          <span className="strip__conn">
            <span
              className={`status-dot ${connectionStatus === "connected" ? "online" : "warn"}`}
              aria-hidden="true"
            />
            {connLabel}
          </span>
        </span>
        <span className="strip__actions">
          {!myParticipant && <Badge tone="neutral" icon={Eye}>Spectating</Badge>}
          <Button variant="ghost" size="sm" icon={ListOrdered} onClick={() => setStatsOpen(true)}>
            Stats
          </Button>
          <Button
            variant="ghost"
            size="sm"
            icon={Users}
            className="strip__teams-btn"
            onClick={() => setTeamsOpen(true)}
          >
            Teams
          </Button>
          {isHost && (
            <Button variant="ghost" size="sm" icon={isPaused ? Play : Pause} onClick={onTogglePause}>
              {isPaused ? "Resume" : "Pause"}
            </Button>
          )}
          <Button variant="outline" size="sm" icon={LogOut} onClick={onLeaveRoom}>
            Leave
          </Button>
        </span>
      </header>

      {connectionStatus !== "connected" && (
        <StatusBanner tone="warn" icon={WifiOff}>
          {connectionStatus === "connecting"
            ? "Connecting to the auction..."
            : "Connection lost. Reconnecting... Bids are disabled until you're back."}
        </StatusBanner>
      )}
      {isPaused && (
        <StatusBanner tone="warn" icon={Pause}>
          {bannerMsg || "Auction paused"}
          {bannerMsg?.startsWith("Only one team")
            ? "."
            : isHost
              ? " · Press Resume to continue."
              : " · Waiting for the host to resume."}
        </StatusBanner>
      )}
      {!isPaused && bannerMsg && (
        <StatusBanner tone="info" icon={Crown}>
          {bannerMsg}
        </StatusBanner>
      )}

      <div className="auction-grid">
        <div className="auction-main">
          {/* On the block */}
          <section className="stage" aria-label="Player on the block">
            {player ? (
              <>
                <div className="stage__player" key={player.room_player_id}>
                  <span className={`avatar ui-role--${player.role}`} aria-hidden="true">
                    {initials(player.name)}
                  </span>
                  <div>
                    <div className="eyebrow stage__eyebrow">On the block</div>
                    <h1 className="stage__name">{player.name}</h1>
                    <div className="stage__chips">
                      <RoleBadge role={player.role} />
                      <CountryChip country={player.country} isOverseas={player.is_overseas} />
                      {player.set_name && <Badge tone="neutral">{player.set_name}</Badge>}
                    </div>
                    <div className="stage__facts">
                      <div className="stage__base">
                        <span className="eyebrow stage__base-label">Base price</span>
                        <MoneyText lakhs={player.effective_base_price} size="lg" />
                      </div>
                    </div>
                  </div>
                </div>

                <div className={`scoreboard ${leaderColor ? "has-leader" : ""}`}>
                  <div className="scoreboard__bid">
                    <div className="eyebrow">
                      {roomState.current_bid !== null ? "Current bid" : "Opening bid"}
                    </div>
                    <span
                      key={roomState.current_bid ?? "opening"}
                      className={`scoreboard__amount ${roomState.current_bid !== null ? "is-new" : ""}`}
                    >
                      {formatLakhs(roomState.current_bid ?? player.effective_base_price)}
                    </span>
                    <div className="scoreboard__leader">
                      {roomState.highest_bidder_team_name ? (
                        <>
                          <TeamChip teamName={roomState.highest_bidder_team_name} size="sm" />
                          {isHighestBidder && <span className="scoreboard__you">You lead</span>}
                        </>
                      ) : (
                        <span>No bids yet</span>
                      )}
                    </div>
                  </div>
                  <Timer
                    remaining={timerRemaining}
                    duration={roomState.timer_duration}
                    paused={isPaused}
                    size={isNarrow ? 96 : 140}
                  />
                </div>
              </>
            ) : (
              <div className="stage__waiting">
                <Gavel size={32} color="var(--text-muted)" aria-hidden="true" />
                <div className="stage__waiting-title">Next player coming up</div>
                {lastResult && <div className="stage__last">Last: {lastResult.text}</div>}
              </div>
            )}
          </section>

          {/* Bid / Pass */}
          {myParticipant ? (
            <div className="actions">
              <div className="actions__row">
                <Button
                  variant="live"
                  size="xl"
                  block
                  icon={Gavel}
                  disabled={Boolean(bidDisabledReason)}
                  aria-describedby="bid-reason"
                  onClick={sendBid}
                >
                  {requiredNextBid != null ? `Bid ${formatLakhs(requiredNextBid)}` : "Bid"}
                </Button>
                <Button
                  variant="danger"
                  size="xl"
                  block
                  icon={SkipForward}
                  disabled={passDisabled}
                  onClick={sendPass}
                >
                  {hasPassed ? "Passed" : "Pass"}
                </Button>
              </div>
              <div
                id="bid-reason"
                className={`actions__reason ${
                  reason && reason.tone !== "warn" ? "actions__reason--neutral" : ""
                } ${reason?.tone === "good" ? "actions__reason--good" : ""}`}
              >
                {reason && (
                  <>
                    <reason.Icon size={16} aria-hidden="true" />
                    <span>{bidDisabledReason}</span>
                  </>
                )}
              </div>
              <div className="actions__hint">
                Keyboard: <kbd>B</kbd> bid · <kbd>P</kbd> pass
              </div>
            </div>
          ) : (
            <div className="spectating">
              <Eye size={16} aria-hidden="true" />
              You're watching this auction. Only teams in the room can bid.
            </div>
          )}

          {/* My franchise */}
          {myParticipant && (
            <section
              className="mine"
              aria-label="Your franchise"
              style={{ "--team": teamColor(myParticipant.team_name) }}
            >
              <div className="mine__team">
                <TeamChip teamName={myParticipant.team_name} username={myParticipant.username} />
              </div>
              <div>
                <span className="eyebrow">Purse left</span>
                <MoneyText lakhs={myParticipant.remaining_purse} className="mine__value" />
              </div>
              <div>
                <span className="eyebrow">Max bid</span>
                <MoneyText lakhs={myParticipant.max_allowed_bid} tone="plain" className="mine__value" />
              </div>
              <div>
                <span className="eyebrow">Squad</span>
                <span
                  className={`mine__value ${
                    myParticipant.players_bought_count >= roomState.max_squad_size ? "is-full" : ""
                  }`}
                >
                  {myParticipant.players_bought_count}/{roomState.max_squad_size}{" "}
                  <small>min {roomState.min_squad_size}</small>
                </span>
              </div>
              <div>
                <span className="eyebrow">Overseas</span>
                <span
                  className={`mine__value ${
                    myParticipant.overseas_bought_count >= roomState.max_overseas ? "is-full" : ""
                  }`}
                >
                  {myParticipant.overseas_bought_count}/{roomState.max_overseas}
                </span>
              </div>
            </section>
          )}

          {/* Feed under the stage on phones and tablets */}
          <section className="panel auction-feed-mobile" aria-label="Live feed">
            <div className="panel__head">
              <h2 className="panel__title">Live feed</h2>
            </div>
            <div className="panel__body">
              <BidFeed bidLog={bidLog} />
            </div>
          </section>
        </div>

        {/* Side panel on desktop */}
        <aside className="auction-side">
          <section className="panel" aria-label="Teams">
            <div className="panel__head">
              <h2 className="panel__title">Teams</h2>
              <span className="muted tabular">{roomState.participants.length}</span>
            </div>
            <div className="panel__body">
              <TeamsList roomState={roomState} myParticipantId={myParticipant?.id} />
            </div>
          </section>
          <section className="panel" aria-label="Live feed">
            <div className="panel__head">
              <h2 className="panel__title">Live feed</h2>
            </div>
            <div className="panel__body">
              <BidFeed bidLog={bidLog} />
            </div>
          </section>
        </aside>
      </div>

      <Drawer open={teamsOpen} onClose={() => setTeamsOpen(false)} title="Teams">
        <TeamsList roomState={roomState} myParticipantId={myParticipant?.id} />
      </Drawer>

      <Drawer open={statsOpen} onClose={() => setStatsOpen(false)} title="Auction stats" wide>
        <AuctionStats roomState={roomState} bidLog={bidLog} />
      </Drawer>

      {/* Screen reader announcements */}
      <div className="sr-only" aria-live="polite">
        {player && roomState.current_bid !== null && roomState.highest_bidder_team_name
          ? `Current bid ${formatLakhs(roomState.current_bid)} by ${roomState.highest_bidder_team_name}`
          : player
          ? `${player.name} on the block. Opening bid ${formatLakhs(player.effective_base_price)}`
          : ""}
      </div>
      <div className="sr-only" aria-live="polite">
        {timerNote}
      </div>
      <div className="sr-only" aria-live="assertive">
        {announcement}
      </div>

      <SoldMoment moment={moment} />
      <Toast message={errorMsg} onClose={clearError} />
    </div>
  );
}
