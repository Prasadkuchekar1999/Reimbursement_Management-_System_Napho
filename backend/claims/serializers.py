"""
Serializers do two jobs:
  - "Input" serializers check the data sent by the frontend (required fields, valid amounts...).
  - "Output" serializers turn claims into JSON.
"""

from django.conf import settings
from django.utils import timezone
from rest_framework import serializers

from .models import AppUser, Claim, ClaimEvent

# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------


class ClaimInputSerializer(serializers.Serializer):
    """Used for creating and editing a claim. Every save is fully checked,
    so a claim is always complete and can be submitted at any time."""

    title = serializers.CharField(max_length=200)  # spaces are trimmed, blank is not allowed
    description = serializers.CharField(required=False, allow_blank=True, default="")
    category = serializers.ChoiceField(choices=Claim.CATEGORY_CHOICES)
    expense_date = serializers.DateField()
    amount = serializers.DecimalField(max_digits=10, decimal_places=2)

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Amount must be more than zero.")
        if value > settings.MAX_CLAIM_AMOUNT:
            raise serializers.ValidationError(
                f"Amount cannot be more than ₹{settings.MAX_CLAIM_AMOUNT:,}."
            )
        return value

    def validate_expense_date(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("Expense date cannot be in the future.")
        return value

    def validate(self, data):
        if data["category"] == Claim.OTHER and not data.get("description"):
            raise serializers.ValidationError(
                {"description": "Please describe the expense when the category is Other."}
            )
        return data


class ClaimUpdateSerializer(ClaimInputSerializer):
    version = serializers.IntegerField()


class VersionSerializer(serializers.Serializer):
    """For actions that need nothing except the version the user saw."""

    version = serializers.IntegerField()


class ApproveSerializer(serializers.Serializer):
    approved_amount = serializers.DecimalField(max_digits=10, decimal_places=2)
    comment = serializers.CharField(required=False, allow_blank=True, default="")
    version = serializers.IntegerField()


class RejectSerializer(serializers.Serializer):
    comment = serializers.CharField(
        error_messages={
            "required": "Please give a reason for rejecting.",
            "blank": "Please give a reason for rejecting.",
        }
    )
    version = serializers.IntegerField()


class PaySerializer(serializers.Serializer):
    payment_reference = serializers.CharField(
        required=False, allow_blank=True, default="", max_length=100
    )
    version = serializers.IntegerField()


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = AppUser
        fields = ["id", "name", "email", "role"]


class ClaimEventSerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(source="actor.name")

    class Meta:
        model = ClaimEvent
        fields = [
            "id", "action", "from_status", "to_status",
            "comment", "changes", "actor_name", "created_at",
        ]


class ClaimSerializer(serializers.ModelSerializer):
    employee_name = serializers.CharField(source="employee.name")
    category_label = serializers.CharField(source="get_category_display")
    is_partially_approved = serializers.BooleanField()
    reviewed_by_name = serializers.SerializerMethodField()
    paid_by_name = serializers.SerializerMethodField()

    class Meta:
        model = Claim
        fields = [
            "id", "employee", "employee_name",
            "title", "description", "category", "category_label", "expense_date", "amount",
            "status", "version", "submission_count", "submitted_at",
            "approved_amount", "is_partially_approved",
            "review_comment", "reviewed_by_name", "reviewed_at",
            "paid_by_name", "paid_at", "payment_reference",
            "created_at", "updated_at",
        ]

    def get_reviewed_by_name(self, claim):
        return claim.reviewed_by.name if claim.reviewed_by else None

    def get_paid_by_name(self, claim):
        return claim.paid_by.name if claim.paid_by else None


class ClaimDetailSerializer(ClaimSerializer):
    """Same as ClaimSerializer plus the full history."""

    events = ClaimEventSerializer(many=True)

    class Meta(ClaimSerializer.Meta):
        fields = ClaimSerializer.Meta.fields + ["events"]
