import { apiRequest } from "./client";

// New Match Sim endpoints (REST only; the auction socket is unchanged).
const base = (code) => `/api/rooms/${encodeURIComponent(code.trim().toUpperCase())}/match-sim`;

export function getMatchSim(code) {
  return apiRequest(base(code));
}

/** Host-only: opens playing-XI selection for every team once the auction is over. */
export function startMatchSim(code) {
  return apiRequest(`${base(code)}/start`, { method: "POST" });
}

/** roomPlayerIds in batting order, No. 1 first. */
export function submitLineup(code, roomPlayerIds) {
  return apiRequest(`${base(code)}/lineup`, {
    method: "PUT",
    body: JSON.stringify({ room_player_ids: roomPlayerIds }),
  });
}
