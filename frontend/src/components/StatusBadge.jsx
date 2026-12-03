import { statusLabel } from "../utils.js";

export default function StatusBadge({ claim }) {
  const partial = claim.is_partially_approved && claim.status === "APPROVED";
  const className = partial ? "badge badge-partial" : `badge badge-${claim.status.toLowerCase()}`;
  return <span className={className}>{statusLabel(claim)}</span>;
}
