import { useEffect, useState } from "react";
import { RefreshCw, Trophy, Users } from "lucide-react";
import { teamsApi } from "../api/client";
import { Badge, Button, CountryChip, MoneyText, RoleBadge, TeamChip } from "../components/ui";
import { formatLakhs } from "../utils/currency";
import { teamColor } from "../utils/teams";

const ROLE_ORDER = ["WK", "BAT", "AR", "BOWL"];
const ROLE_LABEL = { WK: "Wicketkeepers", BAT: "Batters", AR: "All-rounders", BOWL: "Bowlers" };

function groupByRole(players) {
  const groups = {};
  players.forEach((p) => {
    (groups[p.role] ??= []).push(p);
  });
  Object.values(groups).forEach((list) => list.sort((a, b) => b.bought_price - a.bought_price));
  const known = ROLE_ORDER.filter((r) => groups[r]);
  const other = Object.keys(groups).filter((r) => !ROLE_ORDER.includes(r));
  return [...known, ...other].map((role) => ({ role, players: groups[role] }));
}

function TeamDetail({ team, isLatest }) {
  const total = team.total_spent + team.remaining_purse;
  const spentPct = total > 0 ? Math.max(0, Math.min(100, (team.total_spent / total) * 100)) : 0;
  const spendByRole = {};
  team.players.forEach((p) => {
    spendByRole[p.role] = (spendByRole[p.role] ?? 0) + p.bought_price;
  });

  return (
    <article className="squad" style={{ "--team": teamColor(team.team_name) }}>
      <header className="squad__head">
        <div>
          {isLatest && <Badge tone="gold">Latest squad</Badge>}
          <div className="squad__name">
            <TeamChip teamName={team.team_name} size="lg" />
          </div>
          <div className="muted squad__date">{new Date(team.created_at).toLocaleString()}</div>
        </div>
        <dl className="squad__stats">
          <div>
            <dt className="eyebrow">Players</dt>
            <dd>{team.player_count}</dd>
          </div>
          <div>
            <dt className="eyebrow">Overseas</dt>
            <dd>{team.overseas_count}</dd>
          </div>
          <div>
            <dt className="eyebrow">Spent</dt>
            <dd>
              <MoneyText lakhs={team.total_spent} tone="plain" />
            </dd>
          </div>
          <div>
            <dt className="eyebrow">Left</dt>
            <dd>
              <MoneyText lakhs={team.remaining_purse} tone="plain" />
            </dd>
          </div>
        </dl>
      </header>

      <div className="squad__body">
        <section aria-label="Spend breakdown" className="squad__spend">
          <div className="spend-bar spend-bar--lg" aria-hidden="true">
            <span className="spend-bar__spent" style={{ width: `${spentPct}%` }} />
          </div>
          <div className="spend-legend">
            <span>
              Spent <MoneyText lakhs={team.total_spent} size="sm" />
            </span>
            <span>
              Left <MoneyText lakhs={team.remaining_purse} size="sm" tone="plain" />
            </span>
          </div>
          <ul className="role-spend">
            {ROLE_ORDER.filter((r) => team.role_breakdown?.[r] || spendByRole[r]).map((r) => {
              const pct = team.total_spent > 0 ? ((spendByRole[r] ?? 0) / team.total_spent) * 100 : 0;
              return (
                <li key={r}>
                  <RoleBadge role={r} size="sm" />
                  <span className="role-spend__count">{team.role_breakdown?.[r] ?? 0}</span>
                  <span className="role-spend__bar">
                    <span style={{ width: `${pct}%` }} />
                  </span>
                  <MoneyText lakhs={spendByRole[r] ?? 0} size="sm" />
                </li>
              );
            })}
          </ul>
        </section>

        <section aria-label="Squad" className="squad__list">
          {team.players.length === 0 ? (
            <p className="muted">No players were bought for this squad.</p>
          ) : (
            groupByRole(team.players).map((g) => (
              <div key={g.role} className="squad-group">
                <span className="squad-group__label">
                  {(ROLE_LABEL[g.role] ?? g.role).toUpperCase()} · {g.players.length}
                </span>
                <ul className="squad__players">
                  {g.players.map((p) => (
                    <li key={p.player_id}>
                      <span className="squad__player">{p.name}</span>
                      <CountryChip country={p.country} isOverseas={p.is_overseas} />
                      <MoneyText lakhs={p.bought_price} size="sm" />
                    </li>
                  ))}
                </ul>
              </div>
            ))
          )}
        </section>
      </div>
    </article>
  );
}

export function MyTeamsPage({ onGoLobby }) {
  const [latestTeam, setLatestTeam] = useState(null);
  const [selectedTeam, setSelectedTeam] = useState(null);
  const [teams, setTeams] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [loadingId, setLoadingId] = useState(null);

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
  }, [reloadKey]);

  async function handleSelectTeam(teamId) {
    setLoadingId(teamId);
    try {
      const detail = await teamsApi.getById(teamId);
      setSelectedTeam(detail);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingId(null);
    }
  }

  if (loading) {
    return (
      <div className="teams-page" aria-busy="true">
        <h1 className="page-title">My Teams</h1>
        <div className="teams-page__grid">
          <div className="skeleton skeleton--list" />
          <div className="skeleton skeleton--detail" />
        </div>
        <span className="sr-only">Loading your saved squads</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="empty">
        <h1 className="page-title">Couldn't load your squads</h1>
        <p className="field__error" role="alert">
          {error}
        </p>
        <Button variant="live" size="lg" icon={RefreshCw} onClick={() => setReloadKey((k) => k + 1)}>
          Try again
        </Button>
      </div>
    );
  }

  if (teams.length === 0) {
    return (
      <div className="empty">
        <Trophy size={40} aria-hidden="true" />
        <h1 className="page-title">No squads yet</h1>
        <p className="muted">Finish an auction and your squad is saved here automatically.</p>
        <Button variant="live" size="lg" icon={Users} onClick={onGoLobby}>
          Go to the lobby
        </Button>
      </div>
    );
  }

  return (
    <div className="teams-page">
      <h1 className="page-title">My Teams</h1>
      <div className="teams-page__grid">
        <nav aria-label="Saved squads" className="history">
          <div className="section-head">
            <h2 className="section-title">History</h2>
            <span className="muted tabular">{teams.length}</span>
          </div>
          <ul>
            {teams.map((t) => {
              const isSelected = selectedTeam?.id === t.id;
              return (
                <li key={t.id}>
                  <button
                    type="button"
                    className={`history__item ${isSelected ? "is-selected" : ""}`}
                    style={{ "--team": teamColor(t.team_name) }}
                    aria-current={isSelected ? "true" : undefined}
                    onClick={() => handleSelectTeam(t.id)}
                    disabled={loadingId === t.id}
                  >
                    <TeamChip teamName={t.team_name} size="sm" />
                    <span className="history__meta">
                      {new Date(t.created_at).toLocaleDateString()} · {t.player_count} players · OS{" "}
                      {t.overseas_count}
                    </span>
                    <span className="history__spent">{formatLakhs(t.total_spent)}</span>
                  </button>
                </li>
              );
            })}
          </ul>
        </nav>

        {selectedTeam && (
          <TeamDetail team={selectedTeam} isLatest={latestTeam && selectedTeam.id === latestTeam.id} />
        )}
      </div>
    </div>
  );
}
