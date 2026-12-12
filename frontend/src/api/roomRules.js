import { apiRequest } from "./client";

/**
 * Host-only: change room rules while the room is still in the waiting room.
 * New endpoint (PATCH /api/rooms/{code}/rules); the server broadcasts the
 * usual ROOM_SNAPSHOT to everyone afterwards, so no socket changes.
 */
export function updateRoomRules(code, payload) {
  return apiRequest(`/api/rooms/${encodeURIComponent(code.trim().toUpperCase())}/rules`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}
