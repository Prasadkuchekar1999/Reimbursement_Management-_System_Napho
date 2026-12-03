import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api.js";
import { CATEGORIES, formatMoney, todayString } from "../utils.js";

const EMPTY_FORM = {
  title: "",
  description: "",
  category: "",
  expense_date: "",
  amount: "",
};

// Used for both "New claim" and "Edit claim" (drafts and rejected claims).
export default function ClaimForm() {
  const { id } = useParams(); // undefined when creating a new claim
  const navigate = useNavigate();

  const [form, setForm] = useState(EMPTY_FORM);
  const [claim, setClaim] = useState(null); // the saved claim when editing
  const [fieldErrors, setFieldErrors] = useState({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  // When editing, load the claim into the form.
  useEffect(() => {
    if (!id) return;
    api(`/claims/${id}/`)
      .then((data) => {
        setClaim(data);
        setForm({
          title: data.title,
          description: data.description,
          category: data.category,
          expense_date: data.expense_date,
          amount: data.amount,
        });
      })
      .catch((err) => setError(err.message));
  }, [id]);

  function updateField(event) {
    setForm({ ...form, [event.target.name]: event.target.value });
  }

  // Saves the claim. If "andSubmit" is true, submits it right after saving.
  async function save(andSubmit) {
    setBusy(true);
    setError("");
    setFieldErrors({});
    try {
      let saved;
      if (claim) {
        saved = await api(`/claims/${claim.id}/`, {
          method: "PUT",
          body: { ...form, version: claim.version },
        });
      } else {
        saved = await api("/claims/", { method: "POST", body: form });
      }
      // Remember the saved claim, so a retry after a failed submit
      // updates this claim instead of creating a duplicate.
      setClaim(saved);

      if (andSubmit) {
        saved = await api(`/claims/${saved.id}/submit/`, {
          method: "POST",
          body: { version: saved.version },
        });
      }
      navigate(`/claims/${saved.id}`);
    } catch (err) {
      setError(err.message);
      setFieldErrors(err.fieldErrors || {});
    } finally {
      setBusy(false);
    }
  }

  function handleSubmit(event) {
    event.preventDefault(); // pressing Enter just saves
    save(false);
  }

  if (claim && !["DRAFT", "REJECTED"].includes(claim.status)) {
    return <p>This claim can no longer be edited. <Link to={`/claims/${claim.id}`}>View claim</Link></p>;
  }

  const isRejected = claim?.status === "REJECTED";

  return (
    <div className="card narrow">
      <h2>{claim ? "Edit claim" : "New claim"}</h2>

      {isRejected && (
        <div className="notice notice-rejected">
          <strong>Rejected by {claim.reviewed_by_name}:</strong> "{claim.review_comment}"
          <div className="small">Correct the claim below and resubmit it.</div>
        </div>
      )}

      {error && <p className="error">{error}</p>}

      <form onSubmit={handleSubmit}>
        <Field label="Title" error={fieldErrors.title}>
          <input name="title" value={form.title} onChange={updateField} maxLength={200} />
        </Field>

        <Field label="Category" error={fieldErrors.category}>
          <select name="category" value={form.category} onChange={updateField}>
            <option value="">-- choose --</option>
            {CATEGORIES.map((c) => (
              <option key={c.value} value={c.value}>{c.label}</option>
            ))}
          </select>
        </Field>

        <div className="row">
          <Field label="Expense date" error={fieldErrors.expense_date}>
            <input type="date" name="expense_date" value={form.expense_date} max={todayString()} onChange={updateField} />
          </Field>

          <Field label="Amount (₹)" error={fieldErrors.amount}>
            <input type="number" name="amount" value={form.amount} min="0.01" step="0.01" onChange={updateField} />
          </Field>
        </div>

        <Field
          label={form.category === "OTHER" ? "Description (required for Other)" : "Description (optional)"}
          error={fieldErrors.description}
        >
          <textarea name="description" rows={3} value={form.description} onChange={updateField} />
        </Field>

        {form.amount > 0 && <p className="muted">You are claiming {formatMoney(form.amount)}.</p>}

        <div className="actions">
          <button type="submit" disabled={busy}>
            {claim ? "Save changes" : "Save as draft"}
          </button>
          <button type="button" className="primary" disabled={busy} onClick={() => save(true)}>
            {isRejected ? "Save & resubmit" : "Save & submit"}
          </button>
          <Link to={claim ? `/claims/${claim.id}` : "/"} className="button">Cancel</Link>
        </div>
      </form>
    </div>
  );
}

function Field({ label, error, children }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
      {error && <span className="field-error">{[].concat(error).join(" ")}</span>}
    </label>
  );
}
