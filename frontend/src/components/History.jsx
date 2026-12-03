import { ACTION_LABELS, formatDateTime } from "../utils.js";

// Timeline of everything that happened to a claim.
export default function History({ events }) {
  return (
    <ol className="history">
      {events.map((event) => (
        <li key={event.id}>
          <div>
            <strong>{ACTION_LABELS[event.action] || event.action}</strong>
            <span className="muted"> by {event.actor_name} · {formatDateTime(event.created_at)}</span>
          </div>

          {event.comment && <div className="history-comment">"{event.comment}"</div>}

          {Object.entries(event.changes).map(([field, [oldValue, newValue]]) => (
            <div key={field} className="muted small">
              {field}: <s>{oldValue || "(empty)"}</s> → {newValue || "(empty)"}
            </div>
          ))}
        </li>
      ))}
    </ol>
  );
}
