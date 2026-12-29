"""Authentication routes: Login, Signup, Logout, Forgot & Reset Password."""

from __future__ import annotations

import sqlite3

from flask import (
    Blueprint,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from backend.models.system_log import record_log
from backend.models.user import (
    consume_reset_token_and_update_password,
    create_password_reset_token,
    create_user,
    get_user_by_email,
    inspect_reset_token,
    update_last_login,
    verify_user_credentials,
)
from backend.services.auth_service import (
    validate_email_format,
    validate_login_form,
    validate_password_policy,
    validate_signup_form,
)
from backend.utils.security import get_safe_next_url, rotate_csrf_token

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Render login form and authenticate user into a hardened Flask session."""
    if g.get("current_user") is not None:
        return redirect(url_for("main.overview"))

    next_url = request.args.get("next") or request.form.get("next") or ""
    errors: dict[str, str] = {}
    form_data = {"email": "", "remember": False}

    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        remember = request.form.get("remember") == "on"
        form_data = {"email": email, "remember": remember}

        errors = validate_login_form(email, password)
        if not errors:
            user = verify_user_credentials(email, password)
            if user is None:
                errors["general"] = "Invalid email address or password."
                record_log(
                    "WARNING",
                    "auth.login",
                    "Failed login attempt",
                    "Rejected login due to invalid credentials.",
                )
            else:
                # Clear prior session contents (prevents session fixation) & rotate CSRF token
                session.clear()
                session["user_id"] = user["id"]
                session.permanent = remember
                rotate_csrf_token()
                update_last_login(user["id"])

                record_log(
                    "INFO",
                    "auth.login",
                    "User signed in",
                    f"Operator id={user['id']} signed in (remember={remember}).",
                )
                flash(f"Welcome back, {user['full_name']}.", "success")
                return redirect(get_safe_next_url(next_url, fallback_endpoint="main.overview"))

    return render_template(
        "auth/login.html",
        errors=errors,
        form_data=form_data,
        next_url=next_url,
    )


@auth_bp.route("/signup", methods=["GET", "POST"])
def signup():
    """Register a new user account with scrypt password hashing."""
    if g.get("current_user") is not None:
        return redirect(url_for("main.overview"))

    errors: dict[str, str] = {}
    form_data = {"full_name": "", "email": ""}

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        form_data = {"full_name": full_name, "email": email}

        errors = validate_signup_form(full_name, email, password, confirm_password)
        if not errors:
            if get_user_by_email(email) is not None:
                errors["email"] = "An account with this email address already exists."
            else:
                try:
                    user = create_user(full_name, email, password)
                except sqlite3.IntegrityError:
                    errors["email"] = "An account with this email address already exists."
                else:
                    record_log(
                        "INFO",
                        "auth.signup",
                        "Account registered",
                        f"New operator account created (id={user['id']}).",
                    )
                    flash(
                        "Account created successfully. Please sign in with your email and password.",
                        "success",
                    )
                    return redirect(url_for("auth.login"))

    return render_template(
        "auth/signup.html",
        errors=errors,
        form_data=form_data,
    )


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    """Honest local-demo password reset flow (no fake email claims)."""
    if g.get("current_user") is not None:
        return redirect(url_for("main.overview"))

    errors: dict[str, str] = {}
    email_value = ""
    submitted = False
    demo_reset_url: str | None = None
    demo_expires_at: str | None = None

    if request.method == "POST":
        email_value = request.form.get("email", "").strip()
        email_err = validate_email_format(email_value)
        if email_err:
            errors["email"] = email_err
        else:
            submitted = True
            user = get_user_by_email(email_value)
            ttl = int(current_app.config.get("RESET_TOKEN_TTL_MINUTES", 15))
            if user is not None:
                raw_token, expires_at = create_password_reset_token(user["id"], ttl_minutes=ttl)
                record_log(
                    "INFO",
                    "auth.reset",
                    "Password reset token issued",
                    f"Single-use local reset token generated for user id={user['id']}.",
                )
                # Expose direct link strictly in local dev/testing when SMTP is unconfigured
                if current_app.config.get("ALLOW_LOCAL_RESET_LINK", False):
                    demo_reset_url = url_for("auth.reset_password", token=raw_token)
                    demo_expires_at = expires_at
            else:
                record_log(
                    "INFO",
                    "auth.reset",
                    "Password reset requested",
                    "Reset request submitted for an unregistered email (no token issued).",
                )

    return render_template(
        "auth/forgot_password.html",
        errors=errors,
        email_value=email_value,
        submitted=submitted,
        demo_reset_url=demo_reset_url,
        demo_expires_at=demo_expires_at,
        allow_local_reset=bool(current_app.config.get("ALLOW_LOCAL_RESET_LINK", False)),
        ttl_minutes=int(current_app.config.get("RESET_TOKEN_TTL_MINUTES", 15)),
    )


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token: str):
    """Consume a single-use reset token and update password hash securely."""
    if g.get("current_user") is not None:
        return redirect(url_for("main.overview"))

    token_info = inspect_reset_token(token)
    if token_info is None:
        return render_template("auth/reset_password.html", token_valid=False, errors={}), 400

    errors: dict[str, str] = {}
    if request.method == "POST":
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        errors = validate_password_policy(password, confirm_password)
        if not errors:
            updated_user = consume_reset_token_and_update_password(token, password)
            if updated_user is None:
                return (
                    render_template("auth/reset_password.html", token_valid=False, errors={}),
                    400,
                )
            record_log(
                "INFO",
                "auth.reset",
                "Password reset completed",
                f"Password updated via single-use token for user id={updated_user['id']}.",
            )
            flash("Your password has been updated. Please sign in with your new password.", "success")
            return redirect(url_for("auth.login"))

    return render_template(
        "auth/reset_password.html",
        token_valid=True,
        token=token,
        account_email=token_info["email"],
        expires_at=token_info["expires_at"],
        errors=errors,
    )


@auth_bp.route("/logout", methods=["POST"])
def logout():
    """Terminate the active user session safely and redirect to login."""
    current = g.get("current_user")
    if current is not None:
        record_log(
            "INFO",
            "auth.logout",
            "User signed out",
            f"Operator id={current['id']} signed out.",
        )
    session.clear()
    rotate_csrf_token()
    flash("You have been signed out safely.", "info")
    return redirect(url_for("auth.login"))
