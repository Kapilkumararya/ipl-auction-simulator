import { useMemo, useState } from "react";
import { ArrowDown, ArrowUp, Lock, Plus, X } from "lucide-react";
import { Button } from "../ui/Button";
import { RoleBadge } from "../ui/RoleBadge";
import {
  BATTING_ZONES,
  PHASE_LABEL,
  formatScore,
  isBattingRole,
  phaseFor,
  slotRating,
  teamOverall,
} from "../../utils/matchSim";

const ROLE_ORDER = { WK: 0, BAT: 1, AR: 2, BOWL: 3 };

function initialSlots(required, savedLineup) {
  const slots = Array(required).fill(null);
  (savedLineup ?? []).slice(0, required).forEach((id, i) => {
    slots[i] = id;
  });
  return slots;
}

function zoneFor(position) {
  return BATTING_ZONES.find((z) => position >= z.from && position <= z.to);
}

function StatLine({ player }) {
  if (isBattingRole(player.role)) {
    return (
      <span className="xi-stats tabular">
        <span>PP {player.bat_pp ?? "–"}</span>
        <span>MID {player.bat_mid ?? "–"}</span>
        <span>DTH {player.bat_death ?? "–"}</span>
      </span>
    );
  }
  return (
    <span className="xi-stats tabular">
      <span>OVR {player.ovr ?? "–"}</span>
    </span>
  );
}

/**
 * Pick a playing XI from your bought players and set the batting order.
 * No drag and drop: tap Add to fill the selected (or first empty) slot, and
 * move players with the arrow buttons, so it works by thumb and by keyboard.
 */
export function XiBuilder({ squad, required, savedLineup, saving, error, onSubmit, onCancel }) {
  const [slots, setSlots] = useState(() => initialSlots(required, savedLineup));
  const [target, setTarget] = useState(null);
  const [announce, setAnnounce] = useState("");

  const byId = useMemo(() => Object.fromEntries(squad.map((p) => [p.room_player_id, p])), [squad]);
  const picked = new Set(slots.filter(Boolean));
  const filled = picked.size;
  const bench = [...squad]
    .filter((p) => !picked.has(p.room_player_id))
    .sort((a, b) => (ROLE_ORDER[a.role] ?? 9) - (ROLE_ORDER[b.role] ?? 9) || (b.ovr ?? 0) - (a.ovr ?? 0));

  const ratings = Array.from({ length: 11 }, (_, i) => slotRating(byId[slots[i]], i + 1));
  const projected = teamOverall(ratings);
  const overseas = slots.filter((id) => id && byId[id]?.is_overseas).length;

  function add(player) {
    const next = [...slots];
    let index = target != null ? target : next.findIndex((id) => id == null);
    if (index === -1) return;
    next[index] = player.room_player_id;
    setSlots(next);
    setAnnounce(`${player.name} batting at No. ${index + 1}`);
    const nextEmpty = next.findIndex((id) => id == null);
    setTarget(target != null && nextEmpty !== -1 ? nextEmpty : null);
  }

  function remove(index) {
    const player = byId[slots[index]];
    const next = [...slots];
    next[index] = null;
    setSlots(next);
    setTarget(index);
    if (player) setAnnounce(`${player.name} removed from No. ${index + 1}`);
  }

  function move(index, delta) {
    const to = index + delta;
    if (to < 0 || to >= slots.length) return;
    const next = [...slots];
    [next[index], next[to]] = [next[to], next[index]];
    setSlots(next);
    setTarget(null);
    const player = byId[next[to]];
    if (player) setAnnounce(`${player.name} moved to No. ${to + 1}`);
  }

  const complete = filled === required;

  return (
    <div className="xi">
      <div className="xi__cols">
        <section className="xi__order" aria-labelledby="xi-order-title">
          <div className="section-head">
            <h3 id="xi-order-title" className="section-title">
              Batting order
            </h3>
            <span className="muted tabular">
              {filled}/{required} · OS {overseas}
            </span>
          </div>
          {required < 11 && (
            <p className="xi__note">
              You bought {required} players, so all of them play. The other {11 - required} slots score 0.
            </p>
          )}
          <ol className="xi-slots">
            {slots.map((id, i) => {
              const pos = i + 1;
              const zone = zoneFor(pos);
              const player = byId[id];
              const phase = player ? phaseFor(player.role, pos) : null;
              const zoneStart = zone && zone.from === pos;
              return (
                <li key={pos} className="xi-slots__item">
                  {zoneStart && (
                    <div className="xi-zone">
                      <span>{zone.title}</span>
                      <span className="xi-zone__phase">
                        {zone.from === zone.to ? `No. ${zone.from}` : `No. ${zone.from}–${zone.to}`} · {zone.phase}
                      </span>
                    </div>
                  )}
                  <div className={`xi-slot ${player ? "" : "xi-slot--empty"} ${target === i ? "is-target" : ""}`}>
                    <span className="xi-slot__no tabular" aria-hidden="true">
                      {pos}
                    </span>
                    {player ? (
                      <>
                        <span className="xi-slot__who">
                          <span className="xi-slot__name">{player.name}</span>
                          <span className="xi-slot__meta">
                            <RoleBadge role={player.role} size="sm" />
                            {player.is_overseas && <span className="xi-os">OS</span>}
                            <span className={`xi-phase xi-phase--${phase}`}>{PHASE_LABEL[phase]}</span>
                          </span>
                        </span>
                        <span className="xi-slot__rating tabular" aria-label={`Rating ${ratings[i]}`}>
                          {ratings[i]}
                        </span>
                        <span className="xi-slot__tools">
                          <button
                            type="button"
                            className="xi-icon"
                            onClick={() => move(i, -1)}
                            disabled={i === 0}
                            aria-label={`Move ${player.name} up to No. ${pos - 1}`}
                          >
                            <ArrowUp size={16} aria-hidden="true" />
                          </button>
                          <button
                            type="button"
                            className="xi-icon"
                            onClick={() => move(i, 1)}
                            disabled={i === slots.length - 1}
                            aria-label={`Move ${player.name} down to No. ${pos + 1}`}
                          >
                            <ArrowDown size={16} aria-hidden="true" />
                          </button>
                          <button
                            type="button"
                            className="xi-icon"
                            onClick={() => remove(i)}
                            aria-label={`Remove ${player.name} from No. ${pos}`}
                          >
                            <X size={16} aria-hidden="true" />
                          </button>
                        </span>
                      </>
                    ) : (
                      <button
                        type="button"
                        className="xi-slot__pick"
                        onClick={() => setTarget(target === i ? null : i)}
                        aria-pressed={target === i}
                      >
                        {target === i ? "Next pick goes here" : "Empty · tap to fill this spot"}
                      </button>
                    )}
                  </div>
                </li>
              );
            })}
          </ol>
        </section>

        <section className="xi__bench" aria-labelledby="xi-bench-title">
          <div className="section-head">
            <h3 id="xi-bench-title" className="section-title">
              Your squad
            </h3>
            <span className="muted tabular">{bench.length} left</span>
          </div>
          {bench.length === 0 ? (
            <p className="muted xi__note">Everyone you bought is in the XI.</p>
          ) : (
            <ul className="xi-bench">
              {bench.map((p) => (
                <li key={p.room_player_id} className="xi-bench__row">
                  <span className="xi-slot__who">
                    <span className="xi-slot__name">{p.name}</span>
                    <span className="xi-slot__meta">
                      <RoleBadge role={p.role} size="sm" />
                      {p.is_overseas && <span className="xi-os">OS</span>}
                      <StatLine player={p} />
                    </span>
                  </span>
                  <Button
                    size="sm"
                    variant="outline"
                    icon={Plus}
                    onClick={() => add(p)}
                    disabled={complete && target == null}
                    aria-label={`Add ${p.name}${target != null ? ` at No. ${target + 1}` : ""}`}
                  >
                    {target != null ? `No. ${target + 1}` : "Add"}
                  </Button>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <div className="xi-bar">
        <div className="xi-bar__score">
          <span className="eyebrow">Team overall</span>
          <span className="xi-bar__value tabular">{formatScore(projected)}</span>
        </div>
        {error && (
          <p className="field__error xi-bar__error" role="alert">
            {error}
          </p>
        )}
        <div className="xi-bar__actions">
          {onCancel && (
            <Button variant="ghost" size="lg" onClick={onCancel} disabled={saving}>
              Cancel
            </Button>
          )}
          <Button
            variant="live"
            size="lg"
            icon={Lock}
            loading={saving}
            disabled={!complete}
            onClick={() => onSubmit(slots)}
          >
            {complete ? "Lock in XI" : `Pick ${required - filled} more`}
          </Button>
        </div>
      </div>
      <p className="sr-only" aria-live="polite">
        {announce}
      </p>
    </div>
  );
}
