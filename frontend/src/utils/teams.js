/**
 * The 10 franchises a player can pick. Short codes only (no logos or full
 * franchise names). Colours are tuned for at least 4.5:1 contrast on --surface.
 */
export const TEAMS = [
  { code: "CSK", color: "#F9CD05" },
  { code: "MI", color: "#3B82F6" },
  { code: "GT", color: "#B5C4D9" },
  { code: "RCB", color: "#EF4444" },
  { code: "SRH", color: "#FF7A1A" },
  { code: "KKR", color: "#A07CF2" },
  { code: "DC", color: "#7CC4FF" },
  { code: "PBKS", color: "#E4677F" },
  { code: "LSG", color: "#2DD4BF" },
  { code: "RR", color: "#F052A6" },
];

const BY_CODE = Object.fromEntries(TEAMS.map((t) => [t.code, t]));

function normalise(name) {
  return String(name ?? "").trim().toUpperCase();
}

// FNV-1a, so older saved squads with free-text names still get a stable colour.
function hash(str) {
  let h = 0x811c9dc5;
  for (let i = 0; i < str.length; i += 1) {
    h ^= str.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return h >>> 0;
}

export function findTeam(name) {
  return BY_CODE[normalise(name)] ?? null;
}

export function teamColor(name) {
  const known = findTeam(name);
  if (known) return known.color;
  const key = normalise(name);
  if (!key) return "var(--text-muted)";
  return TEAMS[hash(key) % TEAMS.length].color;
}

/** Short label for badges: the team code, or initials for older free-text names. */
export function teamCode(name) {
  const known = findTeam(name);
  if (known) return known.code;
  const words = normalise(name).split(/\s+/).filter(Boolean);
  if (words.length === 0) return "?";
  if (words.length === 1) return words[0].slice(0, 3);
  return words
    .slice(0, 3)
    .map((w) => w[0])
    .join("");
}
