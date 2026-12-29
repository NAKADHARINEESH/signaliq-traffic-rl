"""Authentication input validation and password policy enforcement."""

from __future__ import annotations

import re

EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


def validate_email_format(email: str) -> str | None:
    """Validate email address format; return error message or None."""
    clean = (email or "").strip()
    if not clean:
        return "Email address is required."
    if len(clean) > 254 or not EMAIL_PATTERN.match(clean):
        return "Please enter a valid email address."
    return None


def validate_password_policy(password: str, confirm_password: str | None = None) -> dict[str, str]:
    """Enforce strong password rules on the backend."""
    errors: dict[str, str] = {}
    pw = password or ""

    if len(pw) < 8:
        errors["password"] = "Password must be at least 8 characters long."
    elif len(pw) > 128:
        errors["password"] = "Password must be 128 characters or fewer."
    elif not re.search(r"[A-Z]", pw):
        errors["password"] = "Password must include at least one uppercase letter."
    elif not re.search(r"[a-z]", pw):
        errors["password"] = "Password must include at least one lowercase letter."
    elif not re.search(r"\d", pw):
        errors["password"] = "Password must include at least one number."

    if confirm_password is not None:
        if not confirm_password:
            errors["confirm_password"] = "Please confirm your password."
        elif pw != confirm_password:
            errors["confirm_password"] = "Passwords do not match."

    return errors


def validate_signup_form(
    full_name: str,
    email: str,
    password: str,
    confirm_password: str,
) -> dict[str, str]:
    """Validate all signup inputs and return field-keyed error messages."""
    errors: dict[str, str] = {}

    clean_name = " ".join((full_name or "").strip().split())
    if not clean_name:
        errors["full_name"] = "Full name is required."
    elif len(clean_name) < 2 or len(clean_name) > 80:
        errors["full_name"] = "Full name must be between 2 and 80 characters."

    email_err = validate_email_format(email)
    if email_err:
        errors["email"] = email_err

    errors.update(validate_password_policy(password, confirm_password))
    return errors


def validate_login_form(email: str, password: str) -> dict[str, str]:
    """Validate login inputs prior to database verification."""
    errors: dict[str, str] = {}
    email_err = validate_email_format(email)
    if email_err:
        errors["email"] = email_err
    if not password:
        errors["password"] = "Password is required."
    return errors
