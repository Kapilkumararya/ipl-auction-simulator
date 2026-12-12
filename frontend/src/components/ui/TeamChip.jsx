import { teamCode, teamColor } from "../../utils/teams";

/**
 * Coloured team code tile + optional name/username.
 * size: "sm" | "md" | "lg"
 */
export function TeamChip({ teamName, username, size = "md", showName = true, className = "" }) {
  const color = teamColor(teamName);
  const code = teamCode(teamName);
  const showFullName = showName && teamName && teamName.toUpperCase() !== code;
  return (
    <span className={`ui-team ui-team--${size} ${className}`} style={{ "--team": color }}>
      <span className="ui-team__tile" aria-hidden="true">
        {code}
      </span>
      {showName && (showFullName || username) && (
        <span className="ui-team__text">
          {showFullName && <span className="ui-team__name">{teamName}</span>}
          {username && (
            <span className={showFullName ? "ui-team__user" : "ui-team__name ui-team__name--user"}>@{username}</span>
          )}
        </span>
      )}
      {!(showName && showFullName) && <span className="sr-only">{teamName}</span>}
    </span>
  );
}
