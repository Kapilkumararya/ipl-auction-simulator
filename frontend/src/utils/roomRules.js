/**
 * Room-rule limits. These mirror backend/app/core/config.py; the server checks
 * them again, so the form is a convenience, not the gatekeeper.
 * Purse is entered in Crores here and sent to the server in Lakhs.
 */
export const LIMITS = {
  purseCr: { min: 50, max: 200, step: 0.5, default: 120 },
  minSquad: { min: 11, max: 18, default: 18 },
  maxSquad: { max: 25, default: 25 }, // lowest allowed = the min squad
  maxOverseas: { min: 4, max: 8, default: 8 },
  timer: { min: 10, max: 60, default: 20 },
  teams: { minToStart: 2, max: 10 },
};

export function defaultRulesForm() {
  return {
    purseCr: String(LIMITS.purseCr.default),
    minSquad: String(LIMITS.minSquad.default),
    maxSquad: String(LIMITS.maxSquad.default),
    maxOverseas: String(LIMITS.maxOverseas.default),
    timer: String(LIMITS.timer.default),
  };
}

/** Room snapshot -> form values (used when the host edits rules in the waiting room). */
export function rulesFormFromRoom(room) {
  return {
    purseCr: String(room.starting_purse / 100),
    minSquad: String(room.min_squad_size),
    maxSquad: String(room.max_squad_size),
    maxOverseas: String(room.max_overseas),
    timer: String(room.default_bid_timer),
  };
}

function whole(value) {
  const n = Number(value);
  return value !== "" && Number.isInteger(n) ? n : null;
}

/**
 * Returns { errors, payload }. errors maps a field to a sentence; payload is
 * the request body (money in Lakhs) and is only set when there are no errors.
 * lowestBaseLakhs is optional: when known, the purse must cover a full min squad.
 */
export function validateRules(form, lowestBaseLakhs) {
  const L = LIMITS;
  const errors = {};

  const purse = Number(form.purseCr);
  if (form.purseCr === "" || Number.isNaN(purse) || purse < L.purseCr.min || purse > L.purseCr.max) {
    errors.purseCr = `Between ₹${L.purseCr.min} Cr and ₹${L.purseCr.max} Cr.`;
  } else if (Math.round(purse * 100) % Math.round(L.purseCr.step * 100) !== 0) {
    errors.purseCr = `Use steps of ₹${L.purseCr.step} Cr.`;
  }

  const minSquad = whole(form.minSquad);
  if (minSquad === null || minSquad < L.minSquad.min || minSquad > L.minSquad.max) {
    errors.minSquad = `Between ${L.minSquad.min} and ${L.minSquad.max}.`;
  }

  const maxSquad = whole(form.maxSquad);
  const maxSquadFloor = errors.minSquad ? L.minSquad.min : minSquad;
  if (maxSquad === null || maxSquad < maxSquadFloor || maxSquad > L.maxSquad.max) {
    errors.maxSquad = `Between ${maxSquadFloor} and ${L.maxSquad.max}.`;
  }

  const maxOverseas = whole(form.maxOverseas);
  if (maxOverseas === null || maxOverseas < L.maxOverseas.min || maxOverseas > L.maxOverseas.max) {
    errors.maxOverseas = `Between ${L.maxOverseas.min} and ${L.maxOverseas.max}.`;
  } else if (maxSquad !== null && maxOverseas > maxSquad) {
    errors.maxOverseas = "Can't be more than the max squad.";
  }

  const timer = whole(form.timer);
  if (timer === null || timer < L.timer.min || timer > L.timer.max) {
    errors.timer = `Between ${L.timer.min} and ${L.timer.max} seconds.`;
  }

  if (!errors.purseCr && !errors.minSquad && lowestBaseLakhs) {
    const neededLakhs = minSquad * lowestBaseLakhs;
    if (Math.round(purse * 100) < neededLakhs) {
      errors.purseCr = `Too small for ${minSquad} players at base price. Use at least ₹${Math.ceil(neededLakhs / 50) / 2} Cr.`;
    }
  }

  if (Object.keys(errors).length) return { errors, payload: null };
  return {
    errors,
    payload: {
      starting_purse: Math.round(purse * 100),
      min_squad_size: minSquad,
      max_squad_size: maxSquad,
      max_overseas: maxOverseas,
      default_bid_timer: timer,
    },
  };
}
