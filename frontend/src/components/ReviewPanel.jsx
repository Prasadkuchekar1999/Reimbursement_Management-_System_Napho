import { useState } from "react";
import { formatMoney } from "../utils.js";

// Approver's approve / reject form, including partial approval.
export default function ReviewPanel({ claim, busy, onAction }) {
  const [approvedAmount, setApprovedAmount] = useState(claim.amount); // full amount by default
  const [comment, setComment] = useState("");

  const claimed = Number(claim.amount);
  const approved = Number(approvedAmount);
  const isPartial = approved > 0 && approved < claimed;

  function approve() {
    const message = isPartial
      ? `Partially approved ${formatMoney(approved)} of ${formatMoney(claimed)}.`
      : "Claim approved.";
    onAction("approve", { approved_amount: approvedAmount, comment }, message);
  }

  function reject() {
    onAction("reject", { comment }, "Claim rejected.");
  }

  return (
    <div className="panel">
      <h3>Review this claim</h3>

      <label className="field">
        <span>Amount to approve (₹) — claimed {formatMoney(claimed)}</span>
        <input type="number" min="0.01" step="0.01" max={claim.amount}
          value={approvedAmount} onChange={(e) => setApprovedAmount(e.target.value)} />
      </label>

      {isPartial && (
        <p className="notice notice-partial">
          Partial approval: {formatMoney(claimed - approved)} will not be paid. A comment is required.
        </p>
      )}
      {approved > claimed && <p className="error">Cannot approve more than the claimed amount.</p>}

      <label className="field">
        <span>Comment {isPartial ? "(required)" : "(required when rejecting)"}</span>
        <textarea rows={2} value={comment} onChange={(e) => setComment(e.target.value)}
          placeholder="e.g. Hotel above policy limit of ₹6,500 per night" />
      </label>

      <div className="actions">
        <button className="primary" disabled={busy} onClick={approve}>
          {isPartial ? `Approve ${formatMoney(approved)}` : "Approve full amount"}
        </button>
        <button className="danger" disabled={busy} onClick={reject}>Reject</button>
      </div>
    </div>
  );
}
