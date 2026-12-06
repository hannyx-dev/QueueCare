class ServiceError(Exception):
    """A business-rule or validation failure that is safe to show to the user."""


class ForbiddenError(ServiceError):
    """The user tried to act on something that is not theirs."""
