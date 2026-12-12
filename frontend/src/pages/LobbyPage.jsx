import { useState } from "react";
import { PlusCircle, LogIn } from "lucide-react";
import { roomsApi } from "../api/client";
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
    setJoining(true);
    try {
      const room = await roomsApi.join(joinCode, { team_name: joinTeamName });
      onEnterRoom(room.code);
    } catch (err) {
      setJoinError(err.message);
    } finally {
      setJoining(false);
    }
  }

  return (
    <div className="lobby-grid">
      <section className="card">
        <h2 className="card-title" style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
          <PlusCircle size={20} color="var(--primary)" />
          Create Auction Room
        </h2>
        <p className="muted" style={{ marginTop: 0, marginBottom: "1.1rem", fontSize: "0.9rem" }}>
          Configure franchise purse, squad rules, and bid timer, then share the 6-character code.
        </p>

        {createError && (
          <div className="error-banner" style={{ marginBottom: "1rem" }}>
            {createError}
          </div>
        )}

        <form className="form-grid" onSubmit={handleCreateRoom}>
          <div className="field">
            <label htmlFor="host-team">Your Franchise Name</label>
            <input
              id="host-team"
              type="text"
              required
              minLength={2}
              value={hostTeamName}
              onChange={(e) => setHostTeamName(e.target.value)}
              placeholder="e.g. Royal Challengers"
            />
          </div>

          <div className="form-row-2">
            <div className="field">
              <label htmlFor="purse">
                Starting Purse (Lakhs) — <strong style={{ color: "var(--primary)" }}>{formatLakhs(startingPurse)}</strong>
              </label>
              <input
                id="purse"
                type="number"
                min={100}
                step={50}
                required
                value={startingPurse}
                onChange={(e) => setStartingPurse(e.target.value)}
              />
            </div>

            <div className="field">
              <label htmlFor="timer">Default Bid Timer (seconds)</label>
              <input
                id="timer"
                type="number"
                min={3}
                max={120}
                required
                value={defaultBidTimer}
                onChange={(e) => setDefaultBidTimer(e.target.value)}
              />
            </div>
          </div>

          <div className="form-row-2">
            <div className="field">
              <label htmlFor="min-squad">Min Squad Size</label>
              <input
                id="min-squad"
                type="number"
                min={1}
                max={30}
                required
                value={minSquadSize}
                onChange={(e) => setMinSquadSize(e.target.value)}
              />
            </div>

            <div className="field">
              <label htmlFor="max-squad">Max Squad Size</label>
              <input
                id="max-squad"
                type="number"
                min={1}
                max={35}
                required
                value={maxSquadSize}
                onChange={(e) => setMaxSquadSize(e.target.value)}
              />
            </div>
          </div>

          <div className="field">
            <label htmlFor="max-os">Max Overseas Players</label>
            <input
              id="max-os"
              type="number"
              min={0}
              max={25}
              required
              value={maxOverseas}
              onChange={(e) => setMaxOverseas(e.target.value)}
            />
          </div>

          <button type="submit" className="btn btn-primary" disabled={creating}>
            {creating ? "Creating Room..." : "Create Room & Open Lobby"}
          </button>
        </form>
      </section>

      <section className="card">
        <h2 className="card-title" style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
          <LogIn size={20} color="var(--accent)" />
          Join Existing Room
        </h2>
        <p className="muted" style={{ marginTop: 0, marginBottom: "1.1rem", fontSize: "0.9rem" }}>
          Enter the 6-character code from your host and pick a unique team name.
        </p>

        {joinError && (
          <div className="error-banner" style={{ marginBottom: "1rem" }}>
            {joinError}
          </div>
        )}

        <form className="form-grid" onSubmit={handleJoinRoom}>
          <div className="field">
            <label htmlFor="join-code">6-Character Room Code</label>
            <input
              id="join-code"
              type="text"
              required
              maxLength={6}
              className="mono"
              style={{ textTransform: "uppercase", letterSpacing: "0.18em", fontWeight: 700 }}
              value={joinCode}
              onChange={(e) => setJoinCode(e.target.value.toUpperCase())}
              placeholder="AB12CD"
            />
          </div>

          <div className="field">
            <label htmlFor="join-team">Your Franchise Name</label>
            <input
              id="join-team"
              type="text"
              required
              minLength={2}
              value={joinTeamName}
              onChange={(e) => setJoinTeamName(e.target.value)}
              placeholder="e.g. Super Kings"
            />
          </div>

          <button type="submit" className="btn btn-secondary" disabled={joining}>
            {joining ? "Joining..." : "Join Auction Room"}
          </button>
        </form>
      </section>
    </div>
  );
}
