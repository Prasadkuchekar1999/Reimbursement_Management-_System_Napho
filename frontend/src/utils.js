// Must match CATEGORY_CHOICES in backend/claims/models.py
export const CATEGORIES = [
  { value: "TRAVEL", label: "Travel" },
  { value: "FOOD", label: "Food" },
  { value: "ACCOMMODATION", label: "Accommodation" },
  { value: "OFFICE_SUPPLIES", label: "Office Supplies" },
  { value: "INTERNET_PHONE", label: "Internet / Phone" },
  { value: "OTHER", label: "Other" },
];

const moneyFormat = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" });

export function formatMoney(value) {
  if (value === null || value === undefined || value === "") {
    return "—";
  }
  return moneyFormat.format(Number(value));
}

export function formatDate(value) {
  return value ? new Date(value).toLocaleDateString("en-IN", { dateStyle: "medium" }) : "—";
}

export function formatDateTime(value) {
  return value
    ? new Date(value).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })
    : "—";
}

export function todayString() {
  const now = new Date();
  const local = new Date(now.getTime() - now.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 10);
}

// Text shown on the status badge. "Partially approved" is an approved claim
// where the approved amount is less than the claimed amount.
export function statusLabel(claim) {
  if (claim.status === "APPROVED" && claim.is_partially_approved) {
    return "Partially approved";
  }
  if (claim.status === "PAID" && claim.is_partially_approved) {
    return "Paid (partial)";
  }
  return claim.status.charAt(0) + claim.status.slice(1).toLowerCase();
}

// Text for each history event.
export const ACTION_LABELS = {
  CREATED: "Created draft",
  UPDATED: "Edited claim",
  SUBMITTED: "Submitted for approval",
  RESUBMITTED: "Resubmitted after correction",
  APPROVED: "Approved",
  PARTIALLY_APPROVED: "Partially approved",
  REJECTED: "Rejected",
  PAID: "Marked as paid",
};
