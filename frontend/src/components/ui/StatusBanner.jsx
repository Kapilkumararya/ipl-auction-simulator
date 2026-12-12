/** tone: "warn" | "info" | "danger" */
export function StatusBanner({ tone = "info", icon: Icon, children, action }) {
  return (
    <div className={`ui-banner ui-banner--${tone}`} role="status">
      {Icon && <Icon size={16} aria-hidden="true" />}
      <span className="ui-banner__text">{children}</span>
      {action}
    </div>
  );
}
