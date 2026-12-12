import { useId } from "react";
import { TEAMS } from "../../utils/teams";

/**
 * Pick one of the 10 franchises. Sends the team code (e.g. "CSK") as the
 * team_name, so no API change is needed. `taken` greys out codes already
 * used in the room, when the caller knows them.
 */
export function TeamPicker({ value, onChange, label = "Pick your franchise", taken = [], error }) {
  const name = useId();
  const takenSet = new Set(taken.map((t) => String(t).toUpperCase()));
  return (
    <fieldset className="picker" aria-describedby={error ? `${name}-err` : undefined}>
      <legend className="picker__legend">{label}</legend>
      <div className="picker__grid">
        {TEAMS.map((t) => {
          const isTaken = takenSet.has(t.code);
          const checked = value === t.code;
          return (
            <label
              key={t.code}
              className={`picker__team ${checked ? "is-checked" : ""} ${isTaken ? "is-taken" : ""}`}
              style={{ "--team": t.color }}
            >
              <input
                type="radio"
                name={name}
                value={t.code}
                checked={checked}
                disabled={isTaken}
                onChange={() => onChange(t.code)}
                required
              />
              <span className="picker__code">{t.code}</span>
              {isTaken && <span className="picker__taken">Taken</span>}
            </label>
          );
        })}
      </div>
      {error && (
        <p className="field__error" id={`${name}-err`}>
          {error}
        </p>
      )}
    </fieldset>
  );
}
