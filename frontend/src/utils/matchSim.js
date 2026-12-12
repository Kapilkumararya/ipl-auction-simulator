/**
 * Match Sim scoring, mirrored from backend app/modules/matchsim/scoring.py so the
 * XI picker can preview the team overall. The server's numbers are final.
 *
 * Batters and keepers: No. 1-3 use bat_pp, No. 4-5 bat_mid, No. 6-11 bat_death.
 * All-rounders and bowlers use their player overall (ovr).
 * Team overall = average over 11 slots; an empty slot counts as 0.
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

const PHASE_KEY = { PP: "bat_pp", MID: "bat_mid", DEATH: "bat_death" };

export function slotRating(player, position) {
  if (!player) return 0;
  const phase = phaseFor(player.role, position);
  const value = phase === "OVR" ? player.ovr : player[PHASE_KEY[phase]] ?? player.ovr;
  return typeof value === "number" ? value : 0;
}

export function teamOverall(ratings) {
  const sum = ratings.reduce((a, b) => a + b, 0);
  return Math.round((sum / XI_SIZE) * 100) / 100;
}

export function formatScore(score) {
  return Number(score ?? 0).toFixed(2);
}
