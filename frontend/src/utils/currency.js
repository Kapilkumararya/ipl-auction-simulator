/**
 * Format integer Lakhs into human-readable INR IPL auction display (e.g. 200 -> ₹2 Cr, 75 -> ₹75 L).
 */
export function formatLakhs(lakhs) {
  if (lakhs === null || lakhs === undefined || Number.isNaN(Number(lakhs))) {
    return "—";
  }
  const value = Number(lakhs);
  if (value >= 100) {
    const crores = value / 100;
    const formatted = Number.isInteger(crores)
      ? crores.toString()
      : crores.toFixed(2).replace(/\.?0+$/, "");
    return `₹${formatted} Cr`;
  }
  return `₹${value} L`;
}
