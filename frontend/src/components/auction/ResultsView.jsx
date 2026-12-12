import { Home, Trophy } from "lucide-react";
import { Badge } from "../ui/Badge";
import { Button } from "../ui/Button";
import { MoneyText } from "../ui/MoneyText";
import { TeamChip } from "../ui/TeamChip";
import { teamColor } from "../../utils/teams";

const ROLE_ORDER = ["WK", "BAT", "AR", "BOWL"];
const ROLE_LABEL = { WK: "Wicketkeepers", BAT: "Batters", AR: "All-rounders", BOWL: "Bowlers" };

function spentOf(roomState, p) {
  return roomState.starting_purse - p.remaining_purse;
}

/** Rank by players bought, then by total spent (more spent ranks higher). */
function rankTeams(roomState) {
  return [...roomState.participants].sort(
    (a, b) =>
      b.players_bought_count - a.players_bought_count || spentOf(roomState, b) - spentOf(roomState, a)
  );
}

function biggestBuy(participants) {
  let best = null;
  participants.forEach((p) => {
    p.bought_players.forEach((bp) => {
      if (!best || bp.sold_price > best.player.sold_price) best = { player: bp, team: p };
    });
  });
  return best;
}

function groupByRole(players) {
  const groups = {};
  players.forEach((bp) => {
    (groups[bp.role] ??= []).push(bp);
  });
  Object.values(groups).forEach((list) => list.sort((a, b) => b.sold_price - a.sold_price));
  const known = ROLE_ORDER.filter((r) => groups[r]);
  const other = Object.keys(groups).filter((r) => !ROLE_ORDER.includes(r));
  return [...known, ...other].map((role) => ({ role, players: groups[role] }));
}

export function ResultsView({ roomState, onGoToMyTeams, onLeaveRoom }) {
  const ranked = rankTeams(roomState);
  const podium = ranked.slice(0, 3);
  const best = biggestBuy(roomState.participants);

  return (
    <div className="results">
      <section className="results__hero" aria-labelledby="results-title">
        <Badge tone="gold" icon={Trophy}>
          Auction complete
        </Badge>
        <h1 id="results-title" className="results__title">
          Final standings
        </h1>
        <p className="muted">
          Room <strong className="tabular">{roomState.code}</strong> has finished every set. All squads are
          saved to My Teams.
        </p>
        <div className="results__actions">
          <Button variant="live" size="lg" icon={Trophy} onClick={onGoToMyTeams}>
            View my teams
          </Button>
          <Button variant="ghost" size="lg" icon={Home} onClick={onLeaveRoom}>
            Back to lobby
          </Button>
        </div>
      </section>

      {podium.length > 0 && (
        <ol className="podium" aria-label="Top teams">
          {podium.map((p, i) => (
            <li
              key={p.id}
              className={`podium__step podium__step--${i + 1}`}
              style={{ "--team": teamColor(p.team_name) }}
            >
              <span className="podium__rank">{i + 1}</span>
              <TeamChip teamName={p.team_name} username={p.username} size="lg" />
              <span className="podium__line">
                {p.players_bought_count} {p.players_bought_count === 1 ? "player" : "players"} ·{" "}
                {p.overseas_bought_count} overseas
              </span>
              <span className="podium__line">
                Spent <MoneyText lakhs={spentOf(roomState, p)} size="sm" />
              </span>
            </li>
          ))}
        </ol>
      )}

      {best && (
        <section className="biggest" aria-label="Biggest buy">
          <div>
            <div className="eyebrow">Biggest buy</div>
            <div className="biggest__name">{best.player.name}</div>
          </div>
          <TeamChip teamName={best.team.team_name} />
          <MoneyText lakhs={best.player.sold_price} size="lg" className="biggest__price" />
        </section>
      )}

      <section aria-labelledby="squads-title" className="results__squads">
        <h2 id="squads-title" className="section-title">
          Squads
        </h2>
        <div className="standings">
          {ranked.map((p) => {
            const spent = spentOf(roomState, p);
            const spentPct =
              roomState.starting_purse > 0
                ? Math.max(0, Math.min(100, (spent / roomState.starting_purse) * 100))
                : 0;
            return (
              <article key={p.id} className="squad-card" style={{ "--team": teamColor(p.team_name) }}>
                <div className="squad-card__head">
                  <TeamChip teamName={p.team_name} username={p.username} />
                  <span className="muted tabular">
                    {p.players_bought_count} · OS {p.overseas_bought_count}
                  </span>
                </div>
                <div>
                  <div className="spend-bar" aria-hidden="true">
                    <span className="spend-bar__spent" style={{ width: `${spentPct}%` }} />
                  </div>
                  <div className="spend-legend">
                    <span>
                      Spent <MoneyText lakhs={spent} size="sm" />
                    </span>
                    <span>
                      Left <MoneyText lakhs={p.remaining_purse} size="sm" tone="plain" />
                    </span>
                  </div>
                </div>
                {p.bought_players.length === 0 ? (
                  <p className="muted">No players bought.</p>
                ) : (
                  groupByRole(p.bought_players).map((g) => (
                    <div key={g.role} className="squad-group">
                      <span className="squad-group__label">
                        {(ROLE_LABEL[g.role] ?? g.role).toUpperCase()} · {g.players.length}
                      </span>
                      <ul>
                        {g.players.map((bp) => (
                          <li key={bp.room_player_id}>
                            <span>
                              {bp.name}
                              {bp.is_overseas && <span className="muted"> · OS</span>}
                            </span>
                            <MoneyText lakhs={bp.sold_price} size="sm" />
                          </li>
                        ))}
                      </ul>
                    </div>
                  ))
                )}
              </article>
            );
          })}
        </div>
      </section>
    </div>
  );
}
