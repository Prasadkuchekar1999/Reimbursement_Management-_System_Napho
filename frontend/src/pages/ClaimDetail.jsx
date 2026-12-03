import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api.js";
import { formatDate, formatDateTime, formatMoney } from "../utils.js";
import StatusBadge from "../components/StatusBadge.jsx";
import History from "../components/History.jsx";
import ReviewPanel from "../components/ReviewPanel.jsx";

export default function ClaimDetail({ user }) {
  const { id } = useParams();
  const navigate = useNavigate();

  const [claim, setClaim] = useState(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [paymentReference, setPaymentReference] = useState("");

  function loadClaim() {
    return api(`/claims/${id}/`).then(setClaim).catch((err) => setError(err.message));
  }

  useEffect(() => {
    loadClaim();
  }, [id]);

  // Runs one action (submit, approve, pay...) and shows the result.
  // If someone else changed the claim first (409), reload so the user sees the latest state.
  async function runAction(path, body, successMessage) {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const updated = await api(`/claims/${claim.id}/${path}/`, {
        method: "POST",
        body: { ...body, version: claim.version },
      });
      setClaim(updated);
      setMessage(successMessage);
    } catch (err) {
      setError(err.message);
      if (err.status === 409) {
        await loadClaim();
      }
    } finally {
      setBusy(false);
    }
  }

  async function deleteDraft() {
    if (!window.confirm("Delete this draft? This cannot be undone.")) return;
    setBusy(true);
    try {
      await api(`/claims/${claim.id}/?version=${claim.version}`, { method: "DELETE" });
      navigate("/");
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  if (!claim) {
    return error ? <p className="error">{error}</p> : <p className="muted">Loading...</p>;
  }

  const isOwner = user.role === "EMPLOYEE" && claim.employee === user.id;
  const isApprover = user.role === "APPROVER";
  const disallowed = claim.approved_amount !== null ? claim.amount - claim.approved_amount : 0;

  return (
    <div className="detail">
      <Link to="/" className="muted">← Back</Link>

      <div className="card">
        <div className="title-row">
          <h2>#{claim.id} · {claim.title}</h2>
          <StatusBadge claim={claim} />
        </div>

        {message && <p className="success">{message}</p>}
        {error && <p className="error">{error}</p>}

        <dl className="details">
          <dt>Employee</dt><dd>{claim.employee_name}</dd>
          <dt>Category</dt><dd>{claim.category_label}</dd>
          <dt>Expense date</dt><dd>{formatDate(claim.expense_date)}</dd>
          <dt>Description</dt><dd>{claim.description || "—"}</dd>
          <dt>Submitted</dt>
          <dd>
            {formatDateTime(claim.submitted_at)}
            {claim.submission_count > 1 && ` (submission #${claim.submission_count})`}
          </dd>
        </dl>

        {/* Amounts: claimed vs approved */}
        <div className="amounts">
          <div><span className="muted">Claimed</span><strong>{formatMoney(claim.amount)}</strong></div>
          <div><span className="muted">Approved</span><strong>{formatMoney(claim.approved_amount)}</strong></div>
          {claim.is_partially_approved && (
            <div><span className="muted">Not approved</span><strong className="red">{formatMoney(disallowed)}</strong></div>
          )}
        </div>

        {/* Outcome of the review */}
        {claim.reviewed_by_name && (
          <div className={`notice ${claim.status === "REJECTED" ? "notice-rejected" : "notice-approved"}`}>
            <strong>
              {claim.status === "REJECTED" ? "Rejected" : claim.is_partially_approved ? "Partially approved" : "Approved"}
              {" "}by {claim.reviewed_by_name}
            </strong>
            {claim.review_comment && <div>"{claim.review_comment}"</div>}
          </div>
        )}
        {claim.status === "PAID" && (
          <div className="notice notice-approved">
            <strong>Paid {formatMoney(claim.approved_amount)}</strong> by {claim.paid_by_name} on{" "}
            {formatDateTime(claim.paid_at)}
            {claim.payment_reference && ` · Ref: ${claim.payment_reference}`}
          </div>
        )}

        {/* Employee actions */}
        {isOwner && claim.status === "DRAFT" && (
          <div className="actions">
            <button className="primary" disabled={busy}
              onClick={() => runAction("submit", {}, "Claim submitted for approval.")}>
              Submit for approval
            </button>
            <Link to={`/claims/${claim.id}/edit`} className="button">Edit</Link>
            <button className="danger" disabled={busy} onClick={deleteDraft}>Delete draft</button>
          </div>
        )}

        {isOwner && claim.status === "REJECTED" && (
          <div className="actions">
            <Link to={`/claims/${claim.id}/edit`} className="button primary">Correct & resubmit</Link>
          </div>
        )}

        {/* Approver actions */}
        {isApprover && claim.status === "SUBMITTED" && (
          <ReviewPanel claim={claim} busy={busy} onAction={runAction} />
        )}

        {isApprover && claim.status === "APPROVED" && (
          <div className="panel">
            <h3>Mark as paid</h3>
            <p className="muted">Amount to pay: <strong>{formatMoney(claim.approved_amount)}</strong></p>
            <div className="actions">
              <input placeholder="Payment reference (optional)" value={paymentReference}
                onChange={(e) => setPaymentReference(e.target.value)} maxLength={100} />
              <button className="primary" disabled={busy}
                onClick={() => runAction("pay", { payment_reference: paymentReference }, "Claim marked as paid.")}>
                Mark as paid
              </button>
            </div>
          </div>
        )}
      </div>

      <div className="card">
        <h3>History</h3>
        <History events={claim.events} />
      </div>
    </div>
  );
}
