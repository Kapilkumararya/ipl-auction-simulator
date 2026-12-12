import { useEffect, useState } from "react";
import { Shield, Trophy } from "lucide-react";
import { teamsApi } from "../api/client";
import { formatLakhs } from "../utils/currency";

function TeamRosterCard({ team, label }) {
  return (
    <div className="card">
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "flex-start",
          flexWrap: "wrap",
          gap: "1rem",
          marginBottom: "1rem",
        }}
      >
        <div>
          {label && (
            <div
              className="coming-soon-pill"
              style={{
                display: "inline-block",
                marginBottom: "0.4rem",
                background: "rgba(245, 158, 11, 0.16)",
                color: "#fcd34d",
                borderColor: "rgba(245, 158, 11, 0.4)",
              }}
            >
              {label}
            </div>
          )}
          <h2 style={{ margin: 0 }}>{team.team_name}</h2>
          <div className="muted" style={{ fontSize: "0.86rem", marginTop: "0.25rem" }}>
            Created {new Date(team.created_at).toLocaleString()} • {team.player_count} players (
            {team.overseas_count} overseas)
          </div>
        </div>

        <div style={{ display: "flex", gap: "1.25rem", textAlign: "right" }}>
          <div>
            <div className="muted" style={{ fontSize: "0.75rem", textTransform: "uppercase" }}>
              Total Spent
            </div>
            <div className="mono" style={{ fontWeight: 800, fontSize: "1.15rem", color: "var(--primary)" }}>
              {formatLakhs(team.total_spent)}
            </div>
          </div>
          <div>
            <div className="muted" style={{ fontSize: "0.75rem", textTransform: "uppercase" }}>
              Purse Left
            </div>
            <div className="mono" style={{ fontWeight: 800, fontSize: "1.15rem", color: "var(--success)" }}>
              {formatLakhs(team.remaining_purse)}
            </div>
          </div>
        </div>
      </div>

      <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", marginBottom: "1rem" }}>
        {Object.entries(team.role_breakdown || {}).map(([role, count]) => (
          <span key={role} className={`role-badge role-${role}`}>
            {role}: {count}
          </span>
        ))}
      </div>

      {team.players.length === 0 ? (
        <p className="muted">No players were drafted into this squad.</p>
      ) : (
        <div style={{ overflowX: "auto" }}>
          <table className="roster-table">
            <thead>
              <tr>
                <th>Player</th>
                <th>Role</th>
                <th>Country</th>
                <th style={{ textAlign: "right" }}>Price</th>
              </tr>
            </thead>
            <tbody>
              {team.players.map((p) => (
                <tr key={p.player_id}>
                  <td style={{ fontWeight: 600 }}>{p.name}</td>
                  <td>
                    <span className={`role-badge role-${p.role}`}>{p.role}</span>
                  </td>
                  <td>
                    {p.country} {p.is_overseas ? "(OS)" : ""}
                  </td>
                  <td className="mono" style={{ textAlign: "right", fontWeight: 700 }}>
                    {formatLakhs(p.bought_price)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export function MyTeamsPage({ onGoLobby }) {
  const [latestTeam, setLatestTeam] = useState(null);
  const [selectedTeam, setSelectedTeam] = useState(null);
  const [teams, setTeams] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const listRes = await teamsApi.listMine(50, 0);
        if (cancelled) return;
        setTeams(listRes.items);
        if (listRes.items.length > 0) {
          const latest = await teamsApi.getLatest();
          if (!cancelled) {
            setLatestTeam(latest);
            setSelectedTeam(latest);
          }
        }
      } catch (err) {
        if (!cancelled && err.status !== 404) {
          setError(err.message);
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleSelectTeam(teamId) {
    try {
      const detail = await teamsApi.getById(teamId);
      setSelectedTeam(detail);
    } catch (err) {
      setError(err.message);
    }
  }

  if (loading) {
    return <div className="card muted">Loading your saved squads...</div>;
  }

  if (error) {
    return <div className="error-banner">{error}</div>;
  }

  if (teams.length === 0) {
    return (
      <div className="card" style={{ textAlign: "center", padding: "2.5rem" }}>
        <Trophy size={40} color="var(--primary)" style={{ marginBottom: "0.75rem" }} />
        <h2 style={{ margin: "0 0 0.4rem 0" }}>No Saved Teams Yet</h2>
        <p className="muted" style={{ marginTop: 0 }}>
          Complete an auction room from start to finish to permanently save your drafted squad here.
        </p>
        <button type="button" className="btn btn-primary" onClick={onGoLobby}>
          Go to Lobby
        </button>
      </div>
    );
  }

  return (
    <div style={{ display: "grid", gap: "1.35rem" }}>
      {selectedTeam && (
        <TeamRosterCard
          team={selectedTeam}
          label={latestTeam && selectedTeam.id === latestTeam.id ? "Latest Drafted Squad" : "Saved Squad"}
        />
      )}

      <div className="card">
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            flexWrap: "wrap",
            gap: "0.75rem",
            marginBottom: "0.85rem",
          }}
        >
          <h3 className="card-title" style={{ margin: 0 }}>
            All Saved Squads ({teams.length})
          </h3>
          <span className="muted" style={{ fontSize: "0.84rem", display: "inline-flex", alignItems: "center", gap: "0.4rem" }}>
            <Shield size={14} color="var(--accent)" />
            Match Simulator (Coming Soon) will let you pit any two saved squads against each other.
          </span>
        </div>

        <div style={{ display: "grid", gap: "0.6rem", maxHeight: "340px", overflowY: "auto" }}>
          {teams.map((t) => {
            const isSelected = selectedTeam?.id === t.id;
            return (
              <button
                key={t.id}
                type="button"
                className={`team-row ${isSelected ? "leading" : ""}`}
                style={{
                  textAlign: "left",
                  width: "100%",
                  cursor: "pointer",
                  color: "var(--text)",
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  gap: "1rem",
                }}
                onClick={() => handleSelectTeam(t.id)}
              >
                <div>
                  <div style={{ fontWeight: 700 }}>{t.team_name}</div>
                  <div className="muted" style={{ fontSize: "0.8rem" }}>
                    {new Date(t.created_at).toLocaleString()} • {t.player_count} players (
                    {t.overseas_count} OS)
                  </div>
                </div>
                <div className="mono" style={{ fontWeight: 700, color: "var(--primary)" }}>
                  {formatLakhs(t.total_spent)} spent
                </div>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
