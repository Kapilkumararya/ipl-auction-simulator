import { Loader2 } from "lucide-react";

/**
 * variant: "live" | "gold" | "ghost" | "danger" | "outline"
 * size: "sm" | "md" | "lg" | "xl"
 */
export function Button({
  variant = "ghost",
  size = "md",
  icon: Icon,
  loading = false,
  block = false,
  className = "",
  children,
  disabled,
  type = "button",
  ...rest
}) {
  const classes = [
    "ui-btn",
    `ui-btn--${variant}`,
    `ui-btn--${size}`,
    block ? "ui-btn--block" : "",
    className,
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <button type={type} className={classes} disabled={disabled || loading} {...rest}>
      {loading ? (
        <Loader2 className="ui-spin" size={size === "xl" ? 22 : 16} aria-hidden="true" />
      ) : (
        Icon && <Icon size={size === "xl" ? 22 : size === "sm" ? 14 : 16} aria-hidden="true" />
      )}
      {children}
    </button>
  );
}
