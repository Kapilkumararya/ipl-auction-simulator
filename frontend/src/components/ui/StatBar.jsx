export function StatBar({ label, value }) {
  const known = typeof value === "number" && !Number.isNaN(value);
  const pct = known ? Math.max(0, Math.min(100, value)) : 0;
  return (
    <div className="ui-stat">
      <div className="ui-stat__head">
        <span className="ui-stat__label">{label}</span>
        <span className="ui-stat__value">{known ? value : "—"}</span>
      </div>
      <div
        className="ui-stat__track"
        role="meter"
        aria-label={`${label} rating`}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={known ? pct : undefined}
      >
        <div className="ui-stat__fill" style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}
