"""
Creates demo users and a few sample claims.

    python manage.py seed
"""

from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from claims import services
from claims.models import AppUser, Claim

USERS = [
    ("Asha Sharma", "asha@example.com", AppUser.EMPLOYEE),
    ("Rahul Verma", "rahul@example.com", AppUser.EMPLOYEE),
    ("Priya Nair", "priya@example.com", AppUser.APPROVER),
    ("Vikram Rao", "vikram@example.com", AppUser.APPROVER),
]


class Command(BaseCommand):
    help = "Create demo users and sample claims"

    def handle(self, *args, **options):
        for name, email, role in USERS:
            AppUser.objects.get_or_create(email=email, defaults={"name": name, "role": role})
        self.stdout.write(self.style.SUCCESS(f"{len(USERS)} users ready."))

        if Claim.objects.exists():
            self.stdout.write("Claims already exist - skipping sample claims.")
            return

        asha = AppUser.objects.get(email="asha@example.com")
        rahul = AppUser.objects.get(email="rahul@example.com")
        today = timezone.localdate()

        # A draft Asha can still edit.
        services.create_claim(asha, {
            "title": "Team lunch", "description": "Lunch with the new joiners",
            "category": "FOOD", "expense_date": today - timedelta(days=2),
            "amount": Decimal("2400.00"),
        })

        # A submitted claim, waiting for an approver (good for trying partial approval).
        hotel = services.create_claim(asha, {
            "title": "Hotel stay - Mumbai client visit", "description": "2 nights",
            "category": "ACCOMMODATION", "expense_date": today - timedelta(days=5),
            "amount": Decimal("8000.00"),
        })
        services.submit_claim(asha, hotel, hotel.version)

        # Another submitted claim from a different employee.
        cab = services.create_claim(rahul, {
            "title": "Airport cab", "description": "",
            "category": "TRAVEL", "expense_date": today - timedelta(days=1),
            "amount": Decimal("1250.50"),
        })
        services.submit_claim(rahul, cab, cab.version)

        self.stdout.write(self.style.SUCCESS("Sample claims created."))
