import { useState } from "react";
import { LogIn, PlusCircle } from "lucide-react";
import { roomsApi } from "../api/client";
import { Button, TeamPicker } from "../components/ui";
import { formatLakhs } from "../utils/currency";

export function LobbyPage({ onEnterRoom }) {
  const [hostTeamName, setHostTeamName] = useState("");
  const [startingPurse, setStartingPurse] = useState(10000);
  const [minSquadSize, setMinSquadSize] = useState(15);
  const [maxSquadSize, setMaxSquadSize] = useState(25);
  const [maxOverseas, setMaxOverseas] = useState(8);
  const [defaultBidTimer, setDefaultBidTimer] = useState(20);
  const [createError, setCreateError] = useState(null);
  const [creating, setCreating] = useState(false);

  const [joinCode, setJoinCode] = useState("");
  const [joinTeamName, setJoinTeamName] = useState("");
  const [joinError, setJoinError] = useState(null);
  const [joining, setJoining] = useState(false);

  async function handleCreateRoom(e) {
    e.preventDefault();
    setCreateError(null);
    if (!hostTeamName) {
      setCreateError("Pick a franchise to host as.");
      return;
    }
    setCreating(true);
    try {
      const room = await roomsApi.create({
        team_name: hostTeamName,
        starting_purse: Number(startingPurse),
        min_squad_size: Number(minSquadSize),
        max_squad_size: Number(maxSquadSize),
        max_overseas: Number(maxOverseas),
        default_bid_timer: Number(defaultBidTimer),
      });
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
        <p className="muted">Host a room and share its code, or join a friend's room. Each room has 10 franchises.</p>
      </header>

      <div className="lobby__grid">
        <section className="panel-card" aria-labelledby="create-title">
          <div className="panel-card__head">
            <PlusCircle size={22} aria-hidden="true" />
            <h2 id="create-title" className="panel-card__title">
              Host a room
            </h2>
          </div>

          <form className="form" onSubmit={handleCreateRoom}>
            <TeamPicker value={hostTeamName} onChange={setHostTeamName} label="Host as" />

            <fieldset className="rules">
              <legend className="picker__legend">Room rules</legend>
              <div className="rules__grid">
                <div className="field">
                  <label htmlFor="purse">Purse per team (in Lakhs)</label>
                  <input
                    id="purse"
                    type="number"
                    inputMode="numeric"
                    min={100}
                    step={50}
                    required
                    value={startingPurse}
                    onChange={(e) => setStartingPurse(e.target.value)}
                  />
                  <span className="field__help">
                    = <strong className="money-inline">{formatLakhs(startingPurse)}</strong> each
                  </span>
                </div>
                <div className="field">
                  <label htmlFor="timer">Bid timer (seconds)</label>
                  <input
                    id="timer"
                    type="number"
                    inputMode="numeric"
                    min={3}
                    max={120}
                    required
                    value={defaultBidTimer}
                    onChange={(e) => setDefaultBidTimer(e.target.value)}
                  />
                  <span className="field__help">Resets after every bid</span>
                </div>
                <div className="field">
                  <label htmlFor="min-squad">Min squad</label>
                  <input
                    id="min-squad"
                    type="number"
                    inputMode="numeric"
                    min={1}
                    max={30}
                    required
                    value={minSquadSize}
                    onChange={(e) => setMinSquadSize(e.target.value)}
                  />
                </div>
                <div className="field">
                  <label htmlFor="max-squad">Max squad</label>
                  <input
                    id="max-squad"
                    type="number"
                    inputMode="numeric"
                    min={1}
                    max={35}
                    required
                    value={maxSquadSize}
                    onChange={(e) => setMaxSquadSize(e.target.value)}
                  />
                </div>
                <div className="field">
                  <label htmlFor="max-os">Max overseas</label>
                  <input
                    id="max-os"
                    type="number"
                    inputMode="numeric"
                    min={0}
                    max={25}
                    required
                    value={maxOverseas}
                    onChange={(e) => setMaxOverseas(e.target.value)}
                  />
                </div>
              </div>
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
              <span className="field__help">6 letters or numbers, from your host</span>
            </div>

            <TeamPicker value={joinTeamName} onChange={setJoinTeamName} label="Join as" />

            {joinError && (
              <p className="field__error" role="alert">
                {joinError}
              </p>
            )}

            <Button type="submit" variant="gold" size="lg" block loading={joining} icon={LogIn}>
              Join room
            </Button>
          </form>
        </section>
      </div>
    </div>
  );
}
