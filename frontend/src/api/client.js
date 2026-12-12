const API_BASE = import.meta.env.VITE_API_BASE_URL || "";

export function getStoredToken() {
  return localStorage.getItem("ipl_auction_token");
}

export function setStoredToken(token) {
  if (token) {
    localStorage.setItem("ipl_auction_token", token);
  } else {
    localStorage.removeItem("ipl_auction_token");
  }
}

export async function apiRequest(path, options = {}) {
  const token = getStoredToken();
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  const isJson = response.headers.get("content-type")?.includes("application/json");
  const body = isJson ? await response.json() : null;

  if (!response.ok) {
    const err = new Error(body?.detail || `Request failed (${response.status})`);
    err.status = response.status;
    throw err;
  }
  return body;
}

export const authApi = {
  register: (payload) =>
    apiRequest("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  login: (payload) =>
    apiRequest("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  me: () => apiRequest("/api/auth/me"),
};

export const roomsApi = {
  create: (payload) =>
    apiRequest("/api/rooms", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  join: (code, payload) =>
    apiRequest(`/api/rooms/${encodeURIComponent(code.trim().toUpperCase())}/join`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getState: (code) =>
    apiRequest(`/api/rooms/${encodeURIComponent(code.trim().toUpperCase())}/state`),
};

export const teamsApi = {
  listMine: (limit = 20, offset = 0) =>
    apiRequest(`/api/users/me/teams?limit=${limit}&offset=${offset}`),
  getLatest: () => apiRequest("/api/users/me/teams/latest"),
  getById: (teamId) => apiRequest(`/api/teams/${teamId}`),
};
