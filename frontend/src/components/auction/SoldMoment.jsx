import { MoneyText } from "../ui/MoneyText";
import { TeamChip } from "../ui/TeamChip";
import { teamCode, teamColor } from "../../utils/teams";

/**
 * Full-screen SOLD (paddle + gold stamp) or UNSOLD (sad face + red stamp)
 * moment. The parent mounts it for ~1.6s and unmounts it. It never blocks
 * clicks (pointer-events: none) and is hidden from screen readers; the page
 * announces the result through its own aria-live region.
 */
export function SoldMoment({ moment }) {
  if (!moment) return null;

  if (moment.kind === "sold") {
    const code = teamCode(moment.teamName);
    const fontSize = code.length >= 4 ? 30 : code.length === 3 ? 36 : 44;
    return (
      <div className="moment moment--sold" aria-hidden="true" style={{ "--team": teamColor(moment.teamName) }}>
        <div className="moment__inner">
          <svg className="paddle" viewBox="0 0 120 200" role="presentation">
            <rect className="paddle__handle" x="52" y="104" width="16" height="92" rx="5" />
            <rect className="paddle__grip" x="52" y="150" width="16" height="46" rx="5" />
            <ellipse className="paddle__head" cx="60" cy="62" rx="56" ry="58" />
            <ellipse className="paddle__ring" cx="60" cy="62" rx="46" ry="48" />
            <text className="paddle__code" x="60" y={62 + fontSize / 3} textAnchor="middle" fontSize={fontSize}>
              {code}
            </text>
          </svg>
          <span className="stamp stamp--sold">Sold</span>
          {moment.playerName && <span className="moment__player">{moment.playerName}</span>}
          <span className="moment__deal">
            {moment.teamName && <TeamChip teamName={moment.teamName} size="lg" />}
            {moment.price != null && <MoneyText lakhs={moment.price} size="lg" />}
          </span>
        </div>
      </div>
    );
  }

  return (
    <div className="moment" aria-hidden="true">
      <div className="moment__inner">
        <span className="moment__sad">😞</span>
        <span className="stamp stamp--unsold">Unsold</span>
        {moment.playerName && <span className="moment__player">{moment.playerName}</span>}
      </div>
    </div>
  );
}
