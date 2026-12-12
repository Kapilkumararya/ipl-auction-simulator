/**
 * Match Sim slot phases, mirrored from backend app/modules/matchsim/scoring.py so
 * the XI picker can label each slot. Scores are computed on the server only and
 * revealed after every XI is locked in; the client never sees player ratings.
 *
 * Batters and keepers: No. 1-3 use bat_pp, No. 4-5 bat_mid, No. 6-11 bat_death.
 * All-rounders and bowlers use their player overall (ovr).
 */
export const XI_SIZE = 11;

export const PHASE_LABEL = { PP: "Powerplay", MID: "Middle", DEATH: "Death", OVR: "Overall" };

export const BATTING_ZONES = [
  { from: 1, to: 3, title: "Openers & top order", phase: "Powerplay" },
  { from: 4, to: 5, title: "Middle order", phase: "Middle overs" },
  { from: 6, to: 11, title: "Finishers & tail", phase: "Death overs" },
];

export function isBattingRole(role) {
  return role === "BAT" || role === "WK";
}

export function phaseFor(role, position) {
  if (!isBattingRole(role)) return "OVR";
  if (position <= 3) return "PP";
  if (position <= 5) return "MID";
  return "DEATH";
}

export function formatScore(score) {
  return Number(score ?? 0).toFixed(2);
}
