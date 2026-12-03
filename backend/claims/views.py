"""
API views. Each view:
  1. finds the logged-in user,
  2. checks the request data with a serializer,
  3. calls a function in services.py (where all the rules are),
  4. returns the claim as JSON.
"""

from rest_framework.decorators import api_view
from rest_framework.response import Response

from . import services
from .auth import get_current_user
from .models import AppUser, Claim
from .serializers import (
    ApproveSerializer,
    ClaimDetailSerializer,
    ClaimInputSerializer,
    ClaimSerializer,
    ClaimUpdateSerializer,
    PaySerializer,
    RejectSerializer,
    UserSerializer,
    VersionSerializer,
)


def validated(serializer_class, data):
    serializer = serializer_class(data=data)
    serializer.is_valid(raise_exception=True)  # returns 400 with field errors if invalid
    return serializer.validated_data


def claim_response(claim, status=200):
    return Response(ClaimDetailSerializer(claim).data, status=status)


@api_view(["GET"])
def user_list(request):
    """Users for the mocked login screen."""
    users = AppUser.objects.order_by("role", "name")
    return Response(UserSerializer(users, many=True).data)


@api_view(["GET", "POST"])
def claim_list(request):
    user = get_current_user(request)

    if request.method == "POST":
        data = validated(ClaimInputSerializer, request.data)
        claim = services.create_claim(user, data)
        return claim_response(claim, status=201)

    claims = services.claims_visible_to(user).select_related("employee")

    # Approver tabs: ?tab=pending or ?tab=reviewed
    tab = request.query_params.get("tab")
    if tab == "pending":
        claims = claims.filter(status=Claim.SUBMITTED)
    elif tab == "reviewed":
        claims = claims.filter(status__in=[Claim.APPROVED, Claim.REJECTED, Claim.PAID])

    return Response(ClaimSerializer(claims, many=True).data)


@api_view(["GET", "PUT", "DELETE"])
def claim_detail(request, claim_id):
    user = get_current_user(request)
    claim = services.get_claim(user, claim_id)

    if request.method == "PUT":
        data = validated(ClaimUpdateSerializer, request.data)
        version = data.pop("version")
        claim = services.update_claim(user, claim, data, version)
        return claim_response(claim)

    if request.method == "DELETE":
        data = validated(VersionSerializer, request.query_params)
        services.delete_claim(user, claim, data["version"])
        return Response(status=204)

    return claim_response(claim)


@api_view(["POST"])
def submit_claim(request, claim_id):
    user = get_current_user(request)
    claim = services.get_claim(user, claim_id)
    data = validated(VersionSerializer, request.data)
    claim = services.submit_claim(user, claim, data["version"])
    return claim_response(claim)


@api_view(["POST"])
def approve_claim(request, claim_id):
    user = get_current_user(request)
    claim = services.get_claim(user, claim_id)
    data = validated(ApproveSerializer, request.data)
    claim = services.approve_claim(
        user, claim, data["approved_amount"], data["comment"], data["version"]
    )
    return claim_response(claim)


@api_view(["POST"])
def reject_claim(request, claim_id):
    user = get_current_user(request)
    claim = services.get_claim(user, claim_id)
    data = validated(RejectSerializer, request.data)
    claim = services.reject_claim(user, claim, data["comment"], data["version"])
    return claim_response(claim)


@api_view(["POST"])
def pay_claim(request, claim_id):
    user = get_current_user(request)
    claim = services.get_claim(user, claim_id)
    data = validated(PaySerializer, request.data)
    claim = services.pay_claim(user, claim, data["payment_reference"], data["version"])
    return claim_response(claim)
