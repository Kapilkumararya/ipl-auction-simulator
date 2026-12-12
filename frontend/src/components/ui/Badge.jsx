/** tone: "neutral" | "live" | "gold" | "danger" | "warn" | "ok" */
export function Badge({ tone = "neutral", icon: Icon, className = "", children, ...rest }) {
  return (
    <span className={`ui-badge ui-badge--${tone} ${className}`} {...rest}>
      {Icon && <Icon size={12} aria-hidden="true" />}
      {children}
    </span>
  );
}
