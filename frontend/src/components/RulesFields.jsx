import { useId } from "react";
import { LIMITS } from "../utils/roomRules";

/**
 * The five room-rule inputs, shared by "Host a room" and the waiting-room
 * "Edit rules" dialog. Values are strings; validation lives in utils/roomRules.
 */
export function RulesFields({ form, onChange, errors = {}, showErrors }) {
  const id = useId();
  const L = LIMITS;
  const set = (key) => (e) => onChange({ ...form, [key]: e.target.value });
  const minSquad = Number(form.minSquad) || L.minSquad.min;

  const field = ({ key, label, help, min, max, step = 1, inputMode = "numeric" }) => {
    const err = showErrors ? errors[key] : null;
    const helpId = `${id}-${key}-help`;
    return (
      <div className="field" key={key}>
        <label htmlFor={`${id}-${key}`}>{label}</label>
        <input
          id={`${id}-${key}`}
          type="number"
          inputMode={inputMode}
          min={min}
          max={max}
          step={step}
          required
          value={form[key]}
          onChange={set(key)}
          aria-invalid={err ? "true" : undefined}
          aria-describedby={helpId}
          className={err ? "is-invalid" : undefined}
        />
        <span id={helpId} className={err ? "field__help field__help--error" : "field__help"}>
          {err || help}
        </span>
      </div>
    );
  };

  return (
    <div className="rules__grid">
      {field({
        key: "purseCr",
        label: "Purse (₹ Cr)",
        min: L.purseCr.min,
        max: L.purseCr.max,
        step: L.purseCr.step,
        inputMode: "decimal",
        help: `${L.purseCr.min} to ${L.purseCr.max} Cr, steps of ${L.purseCr.step}`,
      })}
      {field({
        key: "timer",
        label: "Bid timer (seconds)",
        min: L.timer.min,
        max: L.timer.max,
        help: `${L.timer.min} to ${L.timer.max}s, resets after every bid`,
      })}
      {field({
        key: "minSquad",
        label: "Min squad",
        min: L.minSquad.min,
        max: L.minSquad.max,
        help: `${L.minSquad.min} to ${L.minSquad.max}`,
      })}
      {field({
        key: "maxSquad",
        label: "Max squad",
        min: minSquad,
        max: L.maxSquad.max,
        help: `${minSquad} to ${L.maxSquad.max}`,
      })}
      {field({
        key: "maxOverseas",
        label: "Max overseas",
        min: L.maxOverseas.min,
        max: L.maxOverseas.max,
        help: `${L.maxOverseas.min} to ${L.maxOverseas.max}`,
      })}
    </div>
  );
}
