const COUNTRIES = {
  India: { code: "IND", flag: "🇮🇳" },
  Australia: { code: "AUS", flag: "🇦🇺" },
  England: { code: "ENG", flag: "" },
  "New Zealand": { code: "NZ", flag: "🇳🇿" },
  "South Africa": { code: "SA", flag: "🇿🇦" },
  "Sri Lanka": { code: "SL", flag: "🇱🇰" },
  "West Indies": { code: "WI", flag: "" },
  Afghanistan: { code: "AFG", flag: "🇦🇫" },
  Bangladesh: { code: "BAN", flag: "🇧🇩" },
  Pakistan: { code: "PAK", flag: "🇵🇰" },
  Netherlands: { code: "NED", flag: "🇳🇱" },
  Ireland: { code: "IRE", flag: "🇮🇪" },
  Zimbabwe: { code: "ZIM", flag: "🇿🇼" },
  USA: { code: "USA", flag: "🇺🇸" },
};

/** { code, flag } for a full country name. Unknown names fall back to 3 letters. */
export function countryInfo(name) {
  if (!name) return { code: "—", flag: "" };
  return COUNTRIES[name] ?? { code: name.slice(0, 3).toUpperCase(), flag: "" };
}
