import { teamColor } from "../../utils/teams";

/**
 * Live feed of bidLog entries, styled by tone. For "bid" lines the team name
 * is the text before " bid " (set by useAuctionSocket), used only for colour.
 */
function lineColor(item) {
  if (item.tone !== "bid") return undefined;
  const idx = item.text.lastIndexOf(" bid ");
  return idx > 0 ? teamColor(item.text.slice(0, idx)) : undefined;
}

export function BidFeed({ bidLog }) {
  if (bidLog.length === 0) {
    return <p className="feed__empty">Bids, passes and results will show here as they happen.</p>;
  }
  return (
    <ol className="feed">
      {bidLog.map((item) => {
        const color = lineColor(item);
        return (
          <li
            key={item.id}
            className={`feed__item feed__item--${item.tone}`}
            style={color ? { "--team": color } : undefined}
          >
            <span className="feed__time">{item.at}</span>
            <span className="feed__text">{item.text}</span>
          </li>
        );
      })}
    </ol>
  );
}
