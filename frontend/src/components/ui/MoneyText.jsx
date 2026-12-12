import { formatLakhs } from "../../utils/currency";

/** Always formats through formatLakhs(). tone: "gold" | "plain" | "muted" | "live" */
export function MoneyText({ lakhs, tone = "gold", size = "md", className = "", ...rest }) {
  return (
    <span className={`ui-money ui-money--${tone} ui-money--${size} ${className}`} {...rest}>
      {formatLakhs(lakhs)}
    </span>
  );
}
