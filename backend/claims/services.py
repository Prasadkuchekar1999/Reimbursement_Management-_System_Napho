"""
All business rules for claims live in this file.

Views only read the request and call one of these functions.
Each function:
  1. checks the user is allowed to do it (role / owner),
  2. checks the claim is in a status where the action is allowed,
  3. saves the change (only if nobody else changed the claim meanwhile),
  4. writes a ClaimEvent so we keep a full history.
"""

from django.db import transaction
from django.utils import timezone

from .errors import ClaimError
from .models import AppUser, Claim, ClaimEvent

# ---------------------------------------------------------------------------
# The state machine: which statuses each action is allowed from.
# Any action not allowed here is rejected with "409 Conflict".
# ---------------------------------------------------------------------------
ALLOWED_FROM = {
    "edit": [Claim.DRAFT, Claim.REJECTED],
    "delete": [Claim.DRAFT],
    "submit": [Claim.DRAFT, Claim.REJECTED],
    "approve": [Claim.SUBMITTED],
    "reject": [Claim.SUBMITTED],
    "pay": [Claim.APPROVED],
}

EDITABLE_FIELDS = ["title", "description", "category", "expense_date", "amount"]

CONFLICT_MESSAGE = "This claim was changed by someone else. Please refresh and try again."


# ---------------------------------------------------------------------------
# Small helper checks
# ---------------------------------------------------------------------------
def require_role(user, role):
    if user.role != role:
        raise ClaimError(f"Only {role.lower()}s can do this.", status_code=403)


def require_owner(user, claim):
    if claim.employee_id != user.id:
        raise ClaimError("You can only change your own claims.", status_code=403)


def require_status(claim, action):
    if claim.status not in ALLOWED_FROM[action]:
        raise ClaimError(
            f"Cannot {action} a claim that is {claim.status.lower()}.", status_code=409
        )


def save_changes(claim, version, **fields):
    """
    Save the given fields, but only if the claim still has the version the
    user saw. If someone else changed it in the meantime (another approver,
    a double click, another browser tab), the version is different, no row
    is updated, and we return a 409 instead of overwriting their change.
    """
    fields["version"] = version + 1
    fields["updated_at"] = timezone.now()

    rows_updated = Claim.objects.filter(id=claim.id, version=version).update(**fields)
    if rows_updated == 0:
        raise ClaimError(CONFLICT_MESSAGE, status_code=409)

    claim.refresh_from_db()


def log_event(claim, actor, action, from_status, comment="", changes=None):
    ClaimEvent.objects.create(
        claim=claim,
        actor=actor,
        action=action,
        from_status=from_status,
        to_status=claim.status,
        comment=comment,
        changes=changes or {},
    )


# ---------------------------------------------------------------------------
# Reading claims
# ---------------------------------------------------------------------------
def claims_visible_to(user):
    """Employees see only their own claims. Approvers see everything except drafts."""
    if user.role == AppUser.EMPLOYEE:
        return Claim.objects.filter(employee=user)
    return Claim.objects.exclude(status=Claim.DRAFT)


def get_claim(user, claim_id):
    claim = claims_visible_to(user).filter(id=claim_id).first()
    if claim is None:
        # Same answer for "does not exist" and "not yours", so we don't leak other claims.
        raise ClaimError("Claim not found.", status_code=404)
    return claim


# ---------------------------------------------------------------------------
# Employee actions
# ---------------------------------------------------------------------------
@transaction.atomic
def create_claim(user, data):
    require_role(user, AppUser.EMPLOYEE)
    claim = Claim.objects.create(employee=user, **data)
    log_event(claim, user, "CREATED", from_status="")
    return claim


@transaction.atomic
def update_claim(user, claim, data, version):
    require_owner(user, claim)
    require_status(claim, "edit")

    # Work out what actually changed, so the history shows old -> new values.
    changes = {}
    for field in EDITABLE_FIELDS:
        old_value = getattr(claim, field)
        new_value = data[field]
        if old_value != new_value:
            changes[field] = [str(old_value), str(new_value)]

    if not changes:
        return claim

    new_values = {field: data[field] for field in changes}
    save_changes(claim, version, **new_values)
    log_event(claim, user, "UPDATED", from_status=claim.status, changes=changes)
    return claim


@transaction.atomic
def delete_claim(user, claim, version):
    require_owner(user, claim)
    require_status(claim, "delete")

    deleted_count, _ = Claim.objects.filter(id=claim.id, version=version).delete()
    if deleted_count == 0:
        raise ClaimError(CONFLICT_MESSAGE, status_code=409)


@transaction.atomic
def submit_claim(user, claim, version):
    """Submit a draft, or resubmit a rejected claim after correcting it."""
    require_owner(user, claim)
    require_status(claim, "submit")

    old_status = claim.status
    is_resubmission = old_status == Claim.REJECTED

    save_changes(
        claim,
        version,
        status=Claim.SUBMITTED,
        submitted_at=timezone.now(),
        submission_count=claim.submission_count + 1,
        # Clear the previous review so the approver starts fresh.
        approved_amount=None,
        review_comment="",
        reviewed_by=None,
        reviewed_at=None,
    )
    action = "RESUBMITTED" if is_resubmission else "SUBMITTED"
    log_event(claim, user, action, from_status=old_status)
    return claim


# ---------------------------------------------------------------------------
# Approver actions
# ---------------------------------------------------------------------------
@transaction.atomic
def approve_claim(user, claim, approved_amount, comment, version):
    """
    Approve a claim fully or partially.
      - approved_amount == claimed amount  -> full approval
      - approved_amount <  claimed amount  -> partial approval (comment required)
    """
    require_role(user, AppUser.APPROVER)
    if claim.employee_id == user.id:
        raise ClaimError("You cannot approve your own claim.", status_code=403)
    require_status(claim, "approve")

    if approved_amount <= 0:
        raise ClaimError(
            "Approved amount must be more than zero. To approve nothing, reject the claim."
        )
    if approved_amount > claim.amount:
        raise ClaimError(
            f"Approved amount cannot be more than the claimed amount (₹{claim.amount})."
        )

    is_partial = approved_amount < claim.amount
    if is_partial and not comment:
        raise ClaimError("Please add a comment explaining why only part of the amount is approved.")

    old_status = claim.status
    save_changes(
        claim,
        version,
        status=Claim.APPROVED,
        approved_amount=approved_amount,
        review_comment=comment,
        reviewed_by=user,
        reviewed_at=timezone.now(),
    )
    action = "PARTIALLY_APPROVED" if is_partial else "APPROVED"
    log_event(claim, user, action, from_status=old_status, comment=comment)
    return claim


@transaction.atomic
def reject_claim(user, claim, comment, version):
    require_role(user, AppUser.APPROVER)
    if claim.employee_id == user.id:
        raise ClaimError("You cannot reject your own claim.", status_code=403)
    require_status(claim, "reject")

    old_status = claim.status
    save_changes(
        claim,
        version,
        status=Claim.REJECTED,
        approved_amount=None,
        review_comment=comment,
        reviewed_by=user,
        reviewed_at=timezone.now(),
    )
    log_event(claim, user, "REJECTED", from_status=old_status, comment=comment)
    return claim


@transaction.atomic
def pay_claim(user, claim, payment_reference, version):
    """Mark an approved claim as paid. The amount paid is the approved amount."""
    require_role(user, AppUser.APPROVER)
    require_status(claim, "pay")

    old_status = claim.status
    save_changes(
        claim,
        version,
        status=Claim.PAID,
        paid_by=user,
        paid_at=timezone.now(),
        payment_reference=payment_reference,
    )
    comment = f"Paid ₹{claim.approved_amount}"
    if payment_reference:
        comment += f" (ref: {payment_reference})"
    log_event(claim, user, "PAID", from_status=old_status, comment=comment)
    return claim
