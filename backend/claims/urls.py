from django.urls import path

from . import views

urlpatterns = [
    path("users/", views.user_list),
    path("claims/", views.claim_list),
    path("claims/<int:claim_id>/", views.claim_detail),
    path("claims/<int:claim_id>/submit/", views.submit_claim),
    path("claims/<int:claim_id>/approve/", views.approve_claim),
    path("claims/<int:claim_id>/reject/", views.reject_claim),
    path("claims/<int:claim_id>/pay/", views.pay_claim),
]
