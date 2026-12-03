"""
Mocked login.

The frontend sends the id of the chosen user in the "X-User-Id" header.
There are no passwords - this is enough for the assignment, not for production.
"""

from .errors import ClaimError
from .models import AppUser


def get_current_user(request):
    user_id = request.headers.get("X-User-Id", "")

    user = None
    if user_id.isdigit():
        user = AppUser.objects.filter(id=int(user_id)).first()

    if user is None:
        raise ClaimError("Please log in first.", status_code=401)
    return user
