import { X } from "lucide-react";

export function Toast({ message, onClose }) {
  if (!message) return null;
  return (
    <div className="ui-toast" role="alert">
      <span className="ui-toast__text">{message}</span>
      {onClose && (
        <button type="button" className="ui-toast__close" onClick={onClose} aria-label="Dismiss message">
          <X size={16} aria-hidden="true" />
        </button>
      )}
    </div>
  );
}
