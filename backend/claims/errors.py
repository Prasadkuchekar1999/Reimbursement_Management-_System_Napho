from rest_framework.exceptions import APIException


class ClaimError(APIException):
    """
    An error with a message we can show to the user.
    DRF turns it into a response like: {"detail": "<message>"} with the given status code.
    """

    def __init__(self, message, status_code=400):
        self.status_code = status_code
        super().__init__(detail=message)
