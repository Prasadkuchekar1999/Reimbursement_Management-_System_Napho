from django.db import models


class AppUser(models.Model):
    """A mocked user. There is no password: you 'log in' by picking a user."""

    EMPLOYEE = "EMPLOYEE"
    APPROVER = "APPROVER"
    ROLE_CHOICES = [(EMPLOYEE, "Employee"), (APPROVER, "Approver")]

    name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)

    def __str__(self):
        return f"{self.name} ({self.role})"


class Claim(models.Model):
    """An expense claim raised by an employee."""

    # Statuses. Draft -> Submitted -> Approved / Rejected -> Paid
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    PAID = "PAID"
    STATUS_CHOICES = [
        (DRAFT, "Draft"),
        (SUBMITTED, "Submitted"),
        (APPROVED, "Approved"),
        (REJECTED, "Rejected"),
        (PAID, "Paid"),
    ]

    OTHER = "OTHER"
    CATEGORY_CHOICES = [
        ("TRAVEL", "Travel"),
        ("FOOD", "Food"),
        ("ACCOMMODATION", "Accommodation"),
        ("OFFICE_SUPPLIES", "Office Supplies"),
        ("INTERNET_PHONE", "Internet / Phone"),
        (OTHER, "Other"),
    ]

    employee = models.ForeignKey(AppUser, on_delete=models.PROTECT, related_name="claims")

    # What the employee fills in
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES)
    expense_date = models.DateField()
    amount = models.DecimalField(max_digits=10, decimal_places=2)  # amount claimed, in ₹

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=DRAFT)

    # Goes up by 1 on every change. Used to detect two people changing
    # the same claim at the same time (see services.save_changes).
    version = models.PositiveIntegerField(default=1)
    submission_count = models.PositiveIntegerField(default=0)
    submitted_at = models.DateTimeField(null=True, blank=True)

    # Filled in by the approver. approved_amount can be less than amount (partial approval).
    approved_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    review_comment = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        AppUser, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    # Filled in when the claim is marked as paid (no real payment happens).
    paid_by = models.ForeignKey(
        AppUser, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    paid_at = models.DateTimeField(null=True, blank=True)
    payment_reference = models.CharField(max_length=100, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-id"]

    def __str__(self):
        return f"Claim #{self.id} - {self.title} ({self.status})"

    @property
    def is_partially_approved(self):
        return self.approved_amount is not None and self.approved_amount < self.amount


class ClaimEvent(models.Model):
    """
    History of a claim. One row is added for every action
    (created, edited, submitted, approved, ...). Rows are never changed.
    """

    claim = models.ForeignKey(Claim, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(AppUser, on_delete=models.PROTECT, related_name="+")
    action = models.CharField(max_length=30)
    from_status = models.CharField(max_length=20, blank=True)
    to_status = models.CharField(max_length=20)
    comment = models.TextField(blank=True)
    # For edits: {"amount": ["8000.00", "7500.00"]} -> field: [old, new]
    changes = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
