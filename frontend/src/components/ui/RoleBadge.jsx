import { Hand, Shield, Swords, Target } from "lucide-react";

const ROLES = {
  BAT: { label: "BAT", title: "Batter", Icon: Swords },
  BOWL: { label: "BOWL", title: "Bowler", Icon: Target },
  AR: { label: "AR", title: "All-rounder", Icon: Shield },
  WK: { label: "WK", title: "Wicketkeeper", Icon: Hand },
};

export function RoleBadge({ role, size = "md" }) {
  const info = ROLES[role] ?? { label: role ?? "—", title: role ?? "Unknown role", Icon: null };
  const { Icon } = info;
  return (
    <span className={`ui-role ui-role--${role} ui-role--${size}`} title={info.title}>
      {Icon && <Icon size={size === "sm" ? 11 : 13} aria-hidden="true" />}
      <span>{info.label}</span>
      <span className="sr-only">{info.title}</span>
    </span>
  );
}
