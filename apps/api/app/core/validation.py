"""Small input-cleaning helpers shared by services that touch user-entered text."""

import re

from app.core.errors import InvalidInput

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def clean_email(email: str | None) -> str | None:
    """Trim and lower-case an optional email; blank becomes ``None``."""
    if email is None or not email.strip():
        return None
    email = email.strip().lower()
    if not EMAIL_RE.match(email) or len(email) > 254:
        raise InvalidInput("invalid email address")
    return email


def clean_name(value: str, label: str, max_len: int = 120) -> str:
    """Trim a display name and enforce a length bound."""
    value = value.strip()
    if not value or len(value) > max_len:
        raise InvalidInput(f"{label} must be 1-{max_len} characters")
    return value
