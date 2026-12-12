import { useEffect, useState } from "react";
import { LogIn, PlusCircle } from "lucide-react";
import { roomsApi } from "../api/client";
import { RulesFields } from "../components/RulesFields";
import { Button, TeamPicker } from "../components/ui";
import { LIMITS, defaultRulesForm, validateRules } from "../utils/roomRules";
import { teamCode } from "../utils/teams";

/**
 * Peek at a room as soon as a full code is typed, so the Join picker can grey
 * out franchises that are taken. Uses the existing GET /state call only.
 */
function useRoomPeek(code) {
  const [peek, setPeek] = useState({ status: "idle", taken: [], message: null });

  useEffect(() => {
    if (code.length !== 6) {
      setPeek({ status: "idle", taken: [], message: null });
      return undefined;
    }
    let cancelled = false;
    setPeek((p) => ({ ...p, status: "loading", message: null }));
    const t = setTimeout(async () => {
      try {
        const room = await roomsApi.getState(code);
        if (cancelled) return;
        const taken = room.participants.map((p) => teamCode(p.team_name));
        let message = null;
        let status = "ok";
        if (room.status !== "LOBBY") {
          status = "closed";
          message = "This auction has already started, so nobody new can join.";
        } else if (room.participants.length >= LIMITS.teams.max) {
          status = "closed";
          message = `This room is full (${LIMITS.teams.max} teams).`;
        }
        setPeek({ status, taken, message });
      } catch (err) {
        if (cancelled) return;
        setPeek({
          status: "error",
          taken: [],
          message: err.status === 404 ? "No room with that code. Check it with your host." : null,
        });
      }
    }, 250);
    return () => {
      cancelled = true;
      clearTimeout(t);
    };
  }, [code]);

  return peek;
}

export function LobbyPage({ onEnterRoom }) {
  const [hostTeamName, setHostTeamName] = useState("");
  const [rules, setRules] = useState(defaultRulesForm);
  const [createError, setCreateError] = useState(null);
  const [creating, setCreating] = useState(false);

  const [joinCode, setJoinCode] = useState("");
  const [joinTeamName, setJoinTeamName] = useState("");
  const [joinError, setJoinError] = useState(null);
  const [joining, setJoining] = useState(false);
  const peek = useRoomPeek(joinCode);
  const { errors: ruleErrors, payload: rulesPayload } = validateRules(rules);

  // If the franchise you picked gets taken while you're on the form, clear it.
  useEffect(() => {
    if (joinTeamName && peek.taken.includes(joinTeamName)) setJoinTeamName("");
  }, [peek.taken, joinTeamName]);

  async function handleCreateRoom(e) {
    e.preventDefault();
    setCreateError(null);
    if (!hostTeamName) {
      setCreateError("Pick a franchise to host as.");
      return;
    }
    if (!rulesPayload) {
      setCreateError("Fix the highlighted room rules first.");
      return;
    }
    setCreating(true);
    try {
      const room = await roomsApi.create({ team_name: hostTeamName, ...rulesPayload });
      onEnterRoom(room.code);
    } catch (err) {
      setCreateError(err.message);
    } finally {
      setCreating(false);
    }
  }

  async function handleJoinRoom(e) {
    e.preventDefault();
    setJoinError(null);
    if (peek.status === "closed" && peek.message) {
      setJoinError(peek.message);
      return;
    }
    if (!joinTeamName) {
      setJoinError("Pick a franchise to join as.");
      return;
    }
    setJoining(true);
    try {
      const room = await roomsApi.join(joinCode, { team_name: joinTeamName });
      onEnterRoom(room.code);
    } catch (err) {
      setJoinError(
        /already taken/i.test(err.message)
          ? `${joinTeamName} is already taken in this room. Pick another franchise.`
          : err.message
      );
    } finally {
      setJoining(false);
    }
  }

  return (
    <div className="lobby">
      <header className="lobby__hero">
        <h1 className="lobby__title">
          Auction <span>Lobby</span>
        </h1>
        <p className="muted">{`Host a room and share its code, or join a friend's room. Each room has up to ${LIMITS.teams.max} franchises, one per player.`}</p>
      </header>

      <div className="lobby__grid">
        <section className="panel-card" aria-labelledby="create-title">
          <div className="panel-card__head">
            <PlusCircle size={22} aria-hidden="true" />
            <h2 id="create-title" className="panel-card__title">
              Host a room
            </h2>
          </div>

          <form className="form" onSubmit={handleCreateRoom} noValidate>
            <TeamPicker value={hostTeamName} onChange={setHostTeamName} label="Host as" />

            <fieldset className="rules">
              <legend className="picker__legend">Room rules</legend>
              <RulesFields
                form={rules}
                onChange={setRules}
                errors={ruleErrors}
                showErrors
              />
              <p className="field__help rules__note">
                Only you, the host, can change these. You can still edit them in the waiting room until the
                auction starts.
              </p>
            </fieldset>

            {createError && (
              <p className="field__error" role="alert">
                {createError}
              </p>
            )}

            <Button type="submit" variant="live" size="lg" block loading={creating} icon={PlusCircle}>
              Create room
            </Button>
          </form>
        </section>

        <section className="panel-card" aria-labelledby="join-title">
          <div className="panel-card__head">
            <LogIn size={22} aria-hidden="true" />
            <h2 id="join-title" className="panel-card__title">
              Join a room
            </h2>
          </div>

          <form className="form" onSubmit={handleJoinRoom}>
            <div className="field">
              <label htmlFor="join-code">Room code</label>
              <input
                id="join-code"
                className="code-input"
                type="text"
                required
                minLength={6}
                maxLength={6}
                autoComplete="off"
                autoCapitalize="characters"
                spellCheck={false}
                value={joinCode}
                onChange={(e) => setJoinCode(e.target.value.toUpperCase().replace(/[^A-Z0-9]/g, ""))}
                placeholder="AB12CD"
              />
              <span className="field__help" aria-live="polite">
                {peek.message ||
                  (peek.status === "loading"
                    ? "Checking room…"
                    : peek.status === "ok"
                      ? `Room found · ${peek.taken.length} of ${LIMITS.teams.max} franchises taken`
                      : "6 letters or numbers, from your host")}
              </span>
            </div>

            <TeamPicker value={joinTeamName} onChange={setJoinTeamName} label="Join as" taken={peek.taken} />

            {joinError && (
              <p className="field__error" role="alert">
                {joinError}
              </p>
            )}

            <Button
              type="submit"
              variant="gold"
              size="lg"
              block
              loading={joining}
              icon={LogIn}
              disabled={peek.status === "closed"}
            >
              Join room
            </Button>
          </form>
        </section>
      </div>
    </div>
  );
}
