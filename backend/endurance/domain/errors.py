"""Domain exceptions. The API layer maps them to HTTP responses in one place."""


class InvalidActivityError(ValueError):
    """An activity summary breaks a domain rule, for example a negative duration.

    It subclasses ValueError, so callers that only know "bad value" still work.
    """
