from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from .models import AppUser, Claim, ClaimEvent


class BaseTest(APITestCase):
    """Creates users and has small helpers so each test reads like a story."""

    def setUp(self):
        self.asha = AppUser.objects.create(name="Asha", email="asha@x.com", role=AppUser.EMPLOYEE)
        self.rahul = AppUser.objects.create(name="Rahul", email="rahul@x.com", role=AppUser.EMPLOYEE)
        self.priya = AppUser.objects.create(name="Priya", email="priya@x.com", role=AppUser.APPROVER)
        self.vikram = AppUser.objects.create(name="Vikram", email="vikram@x.com", role=AppUser.APPROVER)

    def login(self, user):
        self.client.credentials(HTTP_X_USER_ID=str(user.id))

    def claim_data(self, **overrides):
        data = {
            "title": "Hotel stay",
            "description": "2 nights",
            "category": "ACCOMMODATION",
            "expense_date": str(timezone.localdate() - timedelta(days=3)),
            "amount": "8000.00",
        }
        data.update(overrides)
        return data

    def create_claim(self, user=None, **overrides):
        self.login(user or self.asha)
        response = self.client.post("/api/claims/", self.claim_data(**overrides), format="json")
        self.assertEqual(response.status_code, 201, response.data)
        return response.data

    def submit(self, claim, user=None):
        self.login(user or self.asha)
        return self.client.post(
            f"/api/claims/{claim['id']}/submit/", {"version": claim["version"]}, format="json"
        )

    def submitted_claim(self, **overrides):
        claim = self.create_claim(**overrides)
        response = self.submit(claim)
        self.assertEqual(response.status_code, 200, response.data)
        return response.data

    def approve(self, claim, amount, comment="", user=None):
        self.login(user or self.priya)
        return self.client.post(
            f"/api/claims/{claim['id']}/approve/",
            {"approved_amount": amount, "comment": comment, "version": claim["version"]},
            format="json",
        )

    def reject(self, claim, comment="Missing receipt", user=None):
        self.login(user or self.priya)
        return self.client.post(
            f"/api/claims/{claim['id']}/reject/",
            {"comment": comment, "version": claim["version"]},
            format="json",
        )

    def pay(self, claim, user=None):
        self.login(user or self.priya)
        return self.client.post(
            f"/api/claims/{claim['id']}/pay/",
            {"payment_reference": "UTR123", "version": claim["version"]},
            format="json",
        )

    def edit(self, claim, user=None, **overrides):
        self.login(user or self.asha)
        data = self.claim_data(**overrides)
        data["version"] = claim["version"]
        return self.client.put(f"/api/claims/{claim['id']}/", data, format="json")


class HappyPathTests(BaseTest):
    def test_full_flow_create_submit_approve_pay(self):
        claim = self.create_claim()
        self.assertEqual(claim["status"], "DRAFT")

        claim = self.submit(claim).data
        self.assertEqual(claim["status"], "SUBMITTED")

        claim = self.approve(claim, "8000.00").data
        self.assertEqual(claim["status"], "APPROVED")
        self.assertFalse(claim["is_partially_approved"])

        claim = self.pay(claim).data
        self.assertEqual(claim["status"], "PAID")
        self.assertEqual(claim["payment_reference"], "UTR123")

        actions = [event["action"] for event in claim["events"]]
        self.assertEqual(actions, ["CREATED", "SUBMITTED", "APPROVED", "PAID"])

    def test_reject_then_correct_and_resubmit(self):
        claim = self.submitted_claim()
        claim = self.reject(claim, "Amount looks too high").data
        self.assertEqual(claim["status"], "REJECTED")
        self.assertEqual(claim["review_comment"], "Amount looks too high")

        # Employee corrects the amount and resubmits.
        claim = self.edit(claim, amount="7000.00").data
        self.assertEqual(claim["status"], "REJECTED")
        claim = self.submit(claim).data

        self.assertEqual(claim["status"], "SUBMITTED")
        self.assertEqual(claim["submission_count"], 2)
        self.assertEqual(claim["review_comment"], "")  # old review is cleared

        actions = [event["action"] for event in claim["events"]]
        self.assertEqual(actions, ["CREATED", "SUBMITTED", "REJECTED", "UPDATED", "RESUBMITTED"])
        update_event = claim["events"][3]
        self.assertEqual(update_event["changes"], {"amount": ["8000.00", "7000.00"]})

    def test_employee_can_edit_and_delete_draft(self):
        claim = self.create_claim()
        claim = self.edit(claim, title="Hotel stay - Pune").data
        self.assertEqual(claim["title"], "Hotel stay - Pune")

        response = self.client.delete(f"/api/claims/{claim['id']}/?version={claim['version']}")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Claim.objects.exists())


class PartialApprovalTests(BaseTest):
    def test_partial_approval_with_comment(self):
        claim = self.submitted_claim(amount="8000.00")
        response = self.approve(claim, "6500.00", comment="Hotel above policy limit")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "APPROVED")
        self.assertEqual(response.data["approved_amount"], "6500.00")
        self.assertTrue(response.data["is_partially_approved"])
        self.assertEqual(response.data["events"][-1]["action"], "PARTIALLY_APPROVED")

    def test_partial_approval_needs_a_comment(self):
        claim = self.submitted_claim(amount="8000.00")
        response = self.approve(claim, "6500.00", comment="")
        self.assertEqual(response.status_code, 400)
        self.assertIn("comment", response.data["detail"])

    def test_cannot_approve_more_than_claimed(self):
        claim = self.submitted_claim(amount="8000.00")
        response = self.approve(claim, "8000.01")
        self.assertEqual(response.status_code, 400)

    def test_cannot_approve_zero(self):
        claim = self.submitted_claim()
        response = self.approve(claim, "0", comment="nothing")
        self.assertEqual(response.status_code, 400)

    def test_paid_amount_is_approved_amount(self):
        claim = self.submitted_claim(amount="8000.00")
        claim = self.approve(claim, "6500.00", comment="Policy limit").data
        claim = self.pay(claim).data
        self.assertEqual(claim["status"], "PAID")
        self.assertIn("6500.00", claim["events"][-1]["comment"])


class InvalidStatusChangeTests(BaseTest):
    def test_cannot_edit_submitted_claim(self):
        claim = self.submitted_claim()
        response = self.edit(claim, title="changed")
        self.assertEqual(response.status_code, 409)

    def test_cannot_delete_submitted_claim(self):
        claim = self.submitted_claim()
        response = self.client.delete(f"/api/claims/{claim['id']}/?version={claim['version']}")
        self.assertEqual(response.status_code, 409)

    def test_cannot_pay_unapproved_claim(self):
        claim = self.submitted_claim()
        self.assertEqual(self.pay(claim).status_code, 409)

    def test_cannot_pay_rejected_claim(self):
        claim = self.reject(self.submitted_claim()).data
        self.assertEqual(self.pay(claim).status_code, 409)

    def test_cannot_approve_paid_claim(self):
        claim = self.approve(self.submitted_claim(), "8000.00").data
        claim = self.pay(claim).data
        self.assertEqual(self.approve(claim, "8000.00").status_code, 409)

    def test_cannot_submit_approved_claim(self):
        claim = self.approve(self.submitted_claim(), "8000.00").data
        self.assertEqual(self.submit(claim).status_code, 409)


class PermissionTests(BaseTest):
    def test_no_login_is_rejected(self):
        response = self.client.get("/api/claims/")
        self.assertEqual(response.status_code, 401)

    def test_unknown_user_is_rejected(self):
        self.client.credentials(HTTP_X_USER_ID="999")
        self.assertEqual(self.client.get("/api/claims/").status_code, 401)

    def test_approver_cannot_create_claim(self):
        self.login(self.priya)
        response = self.client.post("/api/claims/", self.claim_data(), format="json")
        self.assertEqual(response.status_code, 403)

    def test_employee_cannot_approve(self):
        claim = self.submitted_claim()
        response = self.approve(claim, "8000.00", user=self.asha)
        self.assertEqual(response.status_code, 403)

    def test_employee_cannot_see_other_employees_claim(self):
        claim = self.create_claim(user=self.asha)
        self.login(self.rahul)
        self.assertEqual(self.client.get(f"/api/claims/{claim['id']}/").status_code, 404)
        self.assertEqual(self.client.get("/api/claims/").data, [])

    def test_approver_cannot_see_drafts(self):
        claim = self.create_claim()
        self.login(self.priya)
        self.assertEqual(self.client.get(f"/api/claims/{claim['id']}/").status_code, 404)

    def test_approver_tabs(self):
        pending = self.submitted_claim(title="pending one")
        reviewed = self.reject(self.submitted_claim(title="reviewed one")).data

        self.login(self.priya)
        pending_ids = [c["id"] for c in self.client.get("/api/claims/?tab=pending").data]
        reviewed_ids = [c["id"] for c in self.client.get("/api/claims/?tab=reviewed").data]
        self.assertEqual(pending_ids, [pending["id"]])
        self.assertEqual(reviewed_ids, [reviewed["id"]])


class ValidationTests(BaseTest):
    def post_claim(self, **overrides):
        self.login(self.asha)
        return self.client.post("/api/claims/", self.claim_data(**overrides), format="json")

    def test_missing_fields_are_all_reported(self):
        self.login(self.asha)
        response = self.client.post("/api/claims/", {}, format="json")
        self.assertEqual(response.status_code, 400)
        for field in ["title", "category", "expense_date", "amount"]:
            self.assertIn(field, response.data)

    def test_blank_title_is_rejected(self):
        self.assertEqual(self.post_claim(title="   ").status_code, 400)

    def test_negative_and_zero_amounts_are_rejected(self):
        self.assertEqual(self.post_claim(amount="-10").status_code, 400)
        self.assertEqual(self.post_claim(amount="0").status_code, 400)

    def test_amount_with_three_decimals_is_rejected(self):
        self.assertEqual(self.post_claim(amount="10.555").status_code, 400)

    def test_amount_above_limit_is_rejected(self):
        self.assertEqual(self.post_claim(amount="500000.01").status_code, 400)

    def test_future_date_is_rejected(self):
        tomorrow = str(timezone.localdate() + timedelta(days=1))
        self.assertEqual(self.post_claim(expense_date=tomorrow).status_code, 400)

    def test_other_category_needs_description(self):
        response = self.post_claim(category="OTHER", description="")
        self.assertEqual(response.status_code, 400)
        self.assertIn("description", response.data)

    def test_reject_needs_comment(self):
        claim = self.submitted_claim()
        response = self.reject(claim, comment="   ")
        self.assertEqual(response.status_code, 400)


class ConcurrencyAndDuplicateTests(BaseTest):
    def test_two_approvers_acting_at_same_time(self):
        """Both approvers loaded the claim at version N. Only the first action wins."""
        claim = self.submitted_claim()

        first = self.approve(claim, "8000.00", user=self.priya)
        second = self.reject(claim, "No receipt", user=self.vikram)

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 409)
        self.assertEqual(Claim.objects.get().status, "APPROVED")

    def test_double_click_submit(self):
        claim = self.create_claim()
        self.assertEqual(self.submit(claim).status_code, 200)
        self.assertEqual(self.submit(claim).status_code, 409)  # same request again
        self.assertEqual(Claim.objects.get().submission_count, 1)

    def test_double_click_pay(self):
        claim = self.approve(self.submitted_claim(), "8000.00").data
        self.assertEqual(self.pay(claim).status_code, 200)
        self.assertEqual(self.pay(claim).status_code, 409)
        self.assertEqual(ClaimEvent.objects.filter(action="PAID").count(), 1)

    def test_edit_with_stale_version(self):
        claim = self.create_claim()
        self.assertEqual(self.edit(claim, title="first edit").status_code, 200)
        # Second tab still has the old version.
        response = self.edit(claim, title="second edit")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(Claim.objects.get().title, "first edit")
