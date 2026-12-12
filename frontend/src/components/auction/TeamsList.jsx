import { ChevronDown, Crown } from "lucide-react";
import { useState } from "react";
import { Badge } from "../ui/Badge";
import { MoneyText } from "../ui/MoneyText";
import { RoleBadge } from "../ui/RoleBadge";
import { TeamChip } from "../ui/TeamChip";
import { teamColor } from "../../utils/teams";

// Squad order: wicketkeepers, batters, all-rounders, bowlers; priciest first within a role.
const ROLE_RANK = { WK: 0, BAT: 1, AR: 2, BOWL: 3 };
function byRole(a, b) {
  return (ROLE_RANK[a.role] ?? 9) - (ROLE_RANK[b.role] ?? 9) || b.sold_price - a.sold_price;
}

export function TeamsList({ roomState, myParticipantId }) {
  const [expandedId, setExpandedId] = useState(null);

  if (roomState.participants.length === 0) {
    return <p className="feed__empty">No teams in this room yet.</p>;
  }

  return (
    <ul className="teams">
      {roomState.participants.map((p) => {
        const isLeading = roomState.highest_bidder_participant_id === p.id;
        const isHost = p.user_id === roomState.host_user_id;
        const expanded = expandedId === p.id;
        const squadFull = p.players_bought_count >= roomState.max_squad_size;
        const osFull = p.overseas_bought_count >= roomState.max_overseas;
        const panelId = `team-squad-${p.id}`;
        return (
          <li
            key={p.id}
            className={`team ${isLeading ? "is-leading" : ""} ${p.is_connected ? "" : "is-offline"}`}
            style={{ "--team": teamColor(p.team_name) }}
          >
            <button
              type="button"
              className="team__toggle"
              aria-expanded={expanded}
              aria-controls={panelId}
              onClick={() => setExpandedId(expanded ? null : p.id)}
            >
              <span className="team__top">
                <TeamChip teamName={p.team_name} username={p.username} size="sm" />
                <span className="team__flags">
                  {isHost && <Crown size={14} color="var(--gold)" aria-label="Host" />}
                  {p.id === myParticipantId && <Badge tone="neutral">You</Badge>}
                  {isLeading && <Badge tone="live">Leading</Badge>}
                  {p.is_passed && <Badge tone="danger">Passed</Badge>}
                  {!p.is_connected && <Badge tone="neutral">Offline</Badge>}
                </span>
              </span>
              <span className="team__stats">
                <span>
                  Purse <MoneyText lakhs={p.remaining_purse} size="sm" />
                </span>
                <span>
                  Max <MoneyText lakhs={p.max_allowed_bid} size="sm" tone="plain" />
                </span>
                <span>
                  <b className={squadFull ? "is-full" : undefined}>
                    {p.players_bought_count}/{roomState.max_squad_size}
                  </b>{" "}
                  · OS{" "}
                  <b className={osFull ? "is-full" : undefined}>
                    {p.overseas_bought_count}/{roomState.max_overseas}
                  </b>
                </span>
                <ChevronDown size={16} className="team__chev" aria-hidden="true" />
              </span>
            </button>
            {expanded && (
              <ul className="team__squad" id={panelId}>
                {p.bought_players.length === 0 ? (
                  <li className="team__squad-empty">No players bought yet</li>
                ) : (
                  [...p.bought_players].sort(byRole).map((bp) => (
                    <li key={bp.room_player_id}>
                      <RoleBadge role={bp.role} size="sm" />
                      <span className="team__squad-name">
                        {bp.name}
                        {bp.is_overseas && <span className="muted"> · OS</span>}
                      </span>
                      <MoneyText lakhs={bp.sold_price} size="sm" />
                    </li>
                  ))
                )}
              </ul>
            )}
          </li>
        );
      })}
    </ul>
  );
}
