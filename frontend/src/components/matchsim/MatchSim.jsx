import { useCallback, useEffect, useRef, useState } from "react";
import { Check, Clock, Play, RefreshCw, Shield, Trophy, Users, WifiOff } from "lucide-react";
import { getMatchSim, startMatchSim, submitLineup } from "../../api/matchSim";
import { Badge } from "../ui/Badge";
import { Button } from "../ui/Button";
import { RoleBadge } from "../ui/RoleBadge";
import { StatusBanner } from "../ui/StatusBanner";
import { TeamChip } from "../ui/TeamChip";
import { teamCode, teamColor } from "../../utils/teams";
import { PHASE_LABEL, formatScore } from "../../utils/matchSim";
import { XiBuilder } from "./XiBuilder";

const POLL_MS = 3000;
const WINNER_MS = 3200;

/** Full-screen winner reveal in the winning team's colour. Decorative; the page announces it via aria-live. */
function WinnerMoment({ teams, score }) {
  const lead = teams[0];
  const code = teamCode(lead);
  return (
    <div className="moment moment--sold moment--winner" aria-hidden="true" style={{ "--team": teamColor(lead) }}>
      <div className="moment__inner">
        <Trophy className="winner__trophy" size={88} strokeWidth={1.5} aria-hidden="true" />
        <span className="stamp stamp--sold">{teams.length > 1 ? "Joint winners" : "Winner"}</span>
        <span className="moment__player">{teams.length > 1 ? teams.map(teamCode).join(" · ") : code}</span>
        <span className="moment__deal">
          <span className="winner__score tabular">{formatScore(score)}</span>
          <span className="winner__score-label">team overall</span>
        </span>
      </div>
    </div>
  );
}

function TeamsReady({ teams }) {
  return (
    <ul className="sim-ready">
      {teams.map((t) => (
        <li key={t.participant_id} className={`sim-ready__row ${t.submitted ? "is-done" : ""}`}>
          <TeamChip teamName={t.team_name} username={t.username} size="sm" />
          {t.squad_size === 0 ? (
            <span className="muted">No players</span>
          ) : t.submitted ? (
            <Badge tone="ok" icon={Check}>
              Locked in
            </Badge>
          ) : (
            <Badge tone="neutral" icon={Clock}>
              Picking
            </Badge>
          )}
        </li>
      ))}
    </ul>
  );
}

function LineupList({ lineup }) {
  return (
    <ol className="sim-lineup">
      {lineup.map((s) => (
        <li key={s.position} className={`sim-lineup__row ${s.room_player_id ? "" : "is-empty"}`}>
          <span className="sim-lineup__no tabular">{s.position}</span>
          <span className="sim-lineup__name">{s.name ?? "Empty slot"}</span>
          {s.role && <RoleBadge role={s.role} size="sm" />}
          {s.phase && <span className={`xi-phase xi-phase--${s.phase}`}>{PHASE_LABEL[s.phase]}</span>}
        </li>
      ))}
    </ol>
  );
}

function Results({ state, myParticipantId }) {
  const results = state.results ?? [];
  const winners = results.filter((r) => r.rank === 1);
  const top = winners[0];
  return (
    <div className="sim-results">
      {top && (
        <div className="sim-champ" style={{ "--team": teamColor(top.team_name) }}>
          <div className="sim-champ__label">
            <Trophy size={18} aria-hidden="true" /> {winners.length > 1 ? "Joint winners" : "Match Sim winner"}
          </div>
          <div className="sim-champ__teams">
            {winners.map((w) => (
              <TeamChip key={w.participant_id} teamName={w.team_name} username={w.username} size="lg" />
            ))}
          </div>
          <div className="sim-champ__score">
            <span className="tabular">{formatScore(top.score)}</span>
            <span className="sim-champ__unit">team overall</span>
          </div>
        </div>
      )}

      <ol className="sim-table" aria-label="Match Sim standings">
        {results.map((r) => (
          <li
            key={r.participant_id}
            className={`sim-table__row ${r.participant_id === myParticipantId ? "is-me" : ""}`}
            style={{ "--team": teamColor(r.team_name) }}
          >
            <details>
              <summary>
                <span className="sim-table__rank tabular">{r.rank}</span>
                <TeamChip teamName={r.team_name} username={r.username} />
                <span className="sim-table__score tabular">{formatScore(r.score)}</span>
                <span className="sim-table__toggle">XI</span>
              </summary>
              <LineupList lineup={r.lineup} />
            </details>
          </li>
        ))}
      </ol>
    </div>
  );
}

/**
 * Match Sim, shown in a finished room. The host opens it, every team picks
 * and orders an XI, and once all are locked in the highest team overall wins.
 * Polls the REST endpoint while picking so every screen moves on together.
 */
export function MatchSim({ roomCode }) {
  const [state, setState] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [offline, setOffline] = useState(false);
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [actionError, setActionError] = useState(null);
  const [winnerShown, setWinnerShown] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  const prevStatus = useRef(null);

  const load = useCallback(async () => {
    try {
      const next = await getMatchSim(roomCode);
      setState(next);
      setLoadError(null);
      setOffline(false);
    } catch (err) {
      if (err.status) setLoadError(err.message);
      else setOffline(true);
    }
  }, [roomCode]);

  useEffect(() => {
    load();
  }, [load]);

  const status = state?.status;
  useEffect(() => {
    if (!status || status === "DONE") return undefined;
    const id = setInterval(load, POLL_MS);
    return () => clearInterval(id);
  }, [status, load]);

  // Winner reveal: once per room per browser tab, when results first arrive.
  useEffect(() => {
    if (!state) return;
    if (state.status === "DONE" && prevStatus.current !== "DONE") {
      const key = `ipl_match_sim_seen_${roomCode}`;
      const names = state.winner_team_names;
      const top = state.results?.[0];
      setAnnouncement(
        `Match Sim result: ${names.join(" and ")} ${names.length > 1 ? "share the win" : "wins"} with a team overall of ${formatScore(top?.score)}`
      );
      if (!sessionStorage.getItem(key)) {
        sessionStorage.setItem(key, "1");
        setWinnerShown(true);
        setTimeout(() => setWinnerShown(false), WINNER_MS);
      }
    }
    prevStatus.current = state.status;
  }, [state, roomCode]);

  async function handleStart() {
    setSaving(true);
    setActionError(null);
    try {
      setState(await startMatchSim(roomCode));
    } catch (err) {
      setActionError(err.message);
    } finally {
      setSaving(false);
    }
  }

  async function handleSubmit(slots) {
    setSaving(true);
    setActionError(null);
    try {
      setState(await submitLineup(roomCode, slots));
      setEditing(false);
    } catch (err) {
      setActionError(err.message);
      load();
    } finally {
      setSaving(false);
    }
  }

  if (!state) {
    return (
      <section id="match-sim" className="sim" aria-labelledby="sim-title">
        <h2 id="sim-title" className="sr-only">
          Match Sim
        </h2>
        {loadError ? (
          <StatusBanner
            tone="danger"
            action={
              <Button size="sm" variant="ghost" icon={RefreshCw} onClick={load}>
                Retry
              </Button>
            }
          >
            Couldn't load Match Sim: {loadError}
          </StatusBanner>
        ) : offline ? (
          <StatusBanner tone="warn" icon={WifiOff}>
            Can't reach the server. Retrying...
          </StatusBanner>
        ) : (
          <div className="skeleton sim__skeleton" role="status" aria-label="Loading Match Sim" />
        )}
      </section>
    );
  }

  const me = state.teams.find((t) => t.participant_id === state.my_participant_id);
  const lockedCount = state.teams.filter((t) => t.submitted).length;
  const iHaveSquad = state.my_squad.length > 0;
  const showBuilder =
    state.status === "PICKING" && me && iHaveSquad && (editing || !state.my_lineup);

  return (
    <section id="match-sim" className="sim" aria-labelledby="sim-title">
      <div className="sim__head">
        <span className="sim__tag">
          <Shield size={14} aria-hidden="true" /> Match Sim
        </span>
        <h2 id="sim-title" className="sim__title">
          {state.status === "DONE"
            ? "Final verdict"
            : state.status === "PICKING"
              ? showBuilder
                ? "Pick your playing XI"
                : "Waiting for every XI"
              : "Who has the best XI?"}
        </h2>
        {state.status !== "DONE" && (
          <p className="sim__lede">
            Batters and keepers at No. 1–3 are judged on powerplay, No. 4–5 on middle overs and No. 6–11 on
            death overs. All-rounders and bowlers count their overall. Ratings stay hidden; every team's
            overall is revealed once all XIs are locked in, and the highest wins.
          </p>
        )}
      </div>

      {offline && (
        <StatusBanner tone="warn" icon={WifiOff}>
          Connection lost. Showing the last update; retrying...
        </StatusBanner>
      )}
      {actionError && !showBuilder && (
        <p className="field__error" role="alert">
          {actionError}
        </p>
      )}

      {state.status === "NOT_STARTED" &&
        (!state.room_completed ? (
          <p className="muted">Match Sim opens once the auction is complete.</p>
        ) : state.is_host ? (
          <div className="sim__cta">
            <Button variant="live" size="xl" icon={Play} loading={saving} onClick={handleStart}>
              Start Match Sim
            </Button>
            <span className="muted">Every team will be asked to pick 11 and set a batting order.</span>
          </div>
        ) : (
          <StatusBanner tone="info" icon={Clock}>
            Waiting for the room owner to start Match Sim.
          </StatusBanner>
        ))}

      {showBuilder && (
        <XiBuilder
          squad={state.my_squad}
          required={state.my_required}
          savedLineup={state.my_lineup}
          saving={saving}
          error={actionError}
          onSubmit={handleSubmit}
          onCancel={state.my_lineup ? () => setEditing(false) : null}
        />
      )}

      {state.status === "PICKING" && !showBuilder && (
        <div className="sim-wait">
          <div className="sim-wait__status">
            <span className="sim-wait__count tabular">
              {lockedCount}/{state.teams.length}
            </span>
            <span>
              teams locked in.
              {me && state.my_lineup ? " Results appear the moment the last XI is in." : ""}
              {me && !iHaveSquad ? " You didn't buy anyone, so you sit this one out." : ""}
              {!me ? " You're watching this room." : ""}
            </span>
          </div>
          <TeamsReady teams={state.teams} />
          {me && state.my_lineup && (
            <Button variant="ghost" size="lg" icon={Users} onClick={() => setEditing(true)}>
              Change my XI
            </Button>
          )}
        </div>
      )}

      {state.status === "DONE" && <Results state={state} myParticipantId={state.my_participant_id} />}

      {winnerShown && state.results?.length > 0 && (
        <WinnerMoment teams={state.winner_team_names} score={state.results[0].score} />
      )}
      <p className="sr-only" aria-live="assertive">
        {announcement}
      </p>
    </section>
  );
}
