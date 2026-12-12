/**
 * Countdown ring. Colour: green > 8s, amber 5–8s, red at 4s or less (pulses).
 * The ring is decorative for screen readers; the page announces key moments.
 */
export function timerState(remaining) {
  if (remaining <= 4) return "hot";
  if (remaining <= 8) return "warn";
  return "ok";
}

export function Timer({ remaining = 0, duration = 0, paused = false, size = 140 }) {
  const safeRemaining = Math.max(0, remaining ?? 0);
  const pct = duration > 0 ? Math.max(0, Math.min(1, safeRemaining / duration)) : 0;
  const stroke = size >= 120 ? 10 : 7;
  const r = (size - stroke) / 2;
  const circumference = 2 * Math.PI * r;
  const state = paused ? "paused" : timerState(safeRemaining);
  const pulsing = !paused && state === "hot" && safeRemaining > 0;

  return (
    <div
      className={`ui-timer ui-timer--${state} ${pulsing ? "is-pulsing" : ""}`}
      style={{ width: size, height: size }}
      aria-hidden="true"
    >
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
        <circle className="ui-timer__track" cx={size / 2} cy={size / 2} r={r} strokeWidth={stroke} />
        <circle
          className="ui-timer__fill"
          cx={size / 2}
          cy={size / 2}
          r={r}
          strokeWidth={stroke}
          strokeDasharray={circumference}
          strokeDashoffset={circumference * (1 - pct)}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
        />
      </svg>
      <div className="ui-timer__label">
        <span className="ui-timer__num">{paused ? "II" : safeRemaining}</span>
        <span className="ui-timer__unit">{paused ? "paused" : "sec"}</span>
      </div>
    </div>
  );
}
