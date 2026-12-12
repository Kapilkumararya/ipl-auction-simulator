import { X } from "lucide-react";
import { useId } from "react";
import { useDialog } from "./useDialog";

/** Bottom sheet on small screens, right-side panel on wide screens. */
export function Drawer({ open, onClose, title, children, wide = false }) {
  const panelRef = useDialog(open, onClose);
  const titleId = useId();
  if (!open) return null;
  return (
    <div className="ui-overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose?.()}>
      <div
        ref={panelRef}
        className={`ui-drawer ${wide ? "ui-drawer--wide" : ""}`}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
      >
        <div className="ui-drawer__head">
          <h2 id={titleId} className="ui-drawer__title">
            {title}
          </h2>
          <button type="button" className="ui-icon-btn" onClick={onClose} aria-label="Close">
            <X size={18} aria-hidden="true" />
          </button>
        </div>
        <div className="ui-drawer__body">{children}</div>
      </div>
    </div>
  );
}
