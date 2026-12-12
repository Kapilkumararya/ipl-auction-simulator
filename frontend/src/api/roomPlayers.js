import { apiRequest } from "./client";

/**
 * Read-only: the room's whole player pool with set and status
 * (GET /api/rooms/{code}/players). Used by the Auction Stats panel.
 */
export function getRoomPlayers(code) {
  return apiRequest(`/api/rooms/${encodeURIComponent(code.trim().toUpperCase())}/players`);
}
