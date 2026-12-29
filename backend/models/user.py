"""SQLite repository for user accounts and single-use password reset tokens."""

from __future__ import annotations

import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any

from werkzeug.security import check_password_hash, generate_password_hash

from backend.database.db import get_db
from backend.utils.security import hash_reset_token


def _to_public_user(row: sqlite3.Row) -> dict[str, Any]:
    """Convert a users row to a safe dict with password_hash strictly stripped."""
    name = str(row["full_name"]).strip()
    parts = [p for p in name.split() if p]
    initials = (parts[0][0] + (parts[-1][0] if len(parts) > 1 else "")).upper() if parts else "OP"
    return {
        "id": row["id"],
        "full_name": name,
        "email": row["email"],
        "role": row["role"],
        "initials": initials,
        "last_login_at": row["last_login_at"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def normalize_email(email: str) -> str:
    """Normalize email consistently for storage and lookup."""
    return email.strip().lower()


def count_users() -> int:
    """Return total registered user count."""
    return int(get_db().execute("SELECT COUNT(*) FROM users;").fetchone()[0])


def get_user_by_id(user_id: int) -> dict[str, Any] | None:
    """Return safe public user dict by primary key, or None."""
    row = get_db().execute(
        """
        SELECT id, full_name, email, role, last_login_at, created_at, updated_at
        FROM users
        WHERE id = ?;
        """,
        (int(user_id),),
    ).fetchone()
    return _to_public_user(row) if row else None


def get_user_by_email(email: str) -> dict[str, Any] | None:
    """Return safe public user dict by normalized email, or None."""
    row = get_db().execute(
        """
        SELECT id, full_name, email, role, last_login_at, created_at, updated_at
        FROM users
        WHERE LOWER(email) = ?;
        """,
        (normalize_email(email),),
    ).fetchone()
    return _to_public_user(row) if row else None


def create_user(full_name: str, email: str, password: str, role: str = "operator") -> dict[str, Any]:
    """Create a user with a secure Werkzeug scrypt password hash."""
    clean_name = " ".join(full_name.strip().split())
    clean_email = normalize_email(email)
    safe_role = role if role in ("admin", "operator") else "operator"
    password_hash = generate_password_hash(password, method="scrypt")

    conn = get_db()
    cursor = conn.execute(
        """
        INSERT INTO users (full_name, email, password_hash, role)
        VALUES (?, ?, ?, ?);
        """,
        (clean_name, clean_email, password_hash, safe_role),
    )
    conn.commit()
    user = get_user_by_id(int(cursor.lastrowid))
    assert user is not None
    return user


def verify_user_credentials(email: str, password: str) -> dict[str, Any] | None:
    """Verify email/password using constant-time Werkzeug hash check."""
    row = get_db().execute(
        """
        SELECT id, full_name, email, password_hash, role, last_login_at, created_at, updated_at
        FROM users
        WHERE LOWER(email) = ?;
        """,
        (normalize_email(email),),
    ).fetchone()
    if row is None:
        return None
    if not check_password_hash(row["password_hash"], password):
        return None
    return _to_public_user(row)


def update_last_login(user_id: int) -> None:
    """Stamp last_login_at timestamp on successful sign-in."""
    conn = get_db()
    conn.execute(
        """
        UPDATE users
        SET last_login_at = datetime('now'),
            updated_at = datetime('now')
        WHERE id = ?;
        """,
        (int(user_id),),
    )
    conn.commit()


def update_user_password(user_id: int, new_password: str) -> None:
    """Replace a user's password hash securely using scrypt."""
    password_hash = generate_password_hash(new_password, method="scrypt")
    conn = get_db()
    conn.execute(
        """
        UPDATE users
        SET password_hash = ?,
            updated_at = datetime('now')
        WHERE id = ?;
        """,
        (password_hash, int(user_id)),
    )
    conn.commit()


def create_password_reset_token(user_id: int, ttl_minutes: int = 15) -> tuple[str, str]:
    """Create a single-use password reset token; persist only its SHA-256 hash.

    Returns:
        (raw_token, expires_at_iso)
    """
    raw_token = secrets.token_urlsafe(32)
    token_hash = hash_reset_token(raw_token)
    expires_at = (datetime.now(timezone.utc) + timedelta(minutes=ttl_minutes)).strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    conn = get_db()
    # Invalidate any previously issued unused tokens for this user
    conn.execute(
        """
        UPDATE password_reset_tokens
        SET used_at = datetime('now')
        WHERE user_id = ? AND used_at IS NULL;
        """,
        (int(user_id),),
    )
    conn.execute(
        """
        INSERT INTO password_reset_tokens (user_id, token_hash, expires_at)
        VALUES (?, ?, ?);
        """,
        (int(user_id), token_hash, expires_at),
    )
    conn.commit()
    return raw_token, expires_at


def inspect_reset_token(raw_token: str) -> dict[str, Any] | None:
    """Return valid (unused, non-expired) reset token metadata + user info."""
    if not raw_token or len(raw_token) < 20:
        return None
    token_hash = hash_reset_token(raw_token)
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    row = get_db().execute(
        """
        SELECT t.id AS token_id, t.user_id, t.expires_at, t.used_at,
               u.full_name, u.email
        FROM password_reset_tokens t
        JOIN users u ON u.id = t.user_id
        WHERE t.token_hash = ?
          AND t.used_at IS NULL
          AND t.expires_at > ?;
        """,
        (token_hash, now_utc),
    ).fetchone()
    return dict(row) if row else None


def consume_reset_token_and_update_password(raw_token: str, new_password: str) -> dict[str, Any] | None:
    """Atomically verify reset token, update password hash, and mark token used."""
    token_info = inspect_reset_token(raw_token)
    if token_info is None:
        return None

    conn = get_db()
    new_hash = generate_password_hash(new_password, method="scrypt")
    conn.execute(
        """
        UPDATE users
        SET password_hash = ?, updated_at = datetime('now')
        WHERE id = ?;
        """,
        (new_hash, int(token_info["user_id"])),
    )
    conn.execute(
        """
        UPDATE password_reset_tokens
        SET used_at = datetime('now')
        WHERE id = ?;
        """,
        (int(token_info["token_id"]),),
    )
    conn.commit()
    return get_user_by_id(int(token_info["user_id"]))
