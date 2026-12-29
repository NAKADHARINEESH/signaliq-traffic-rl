"""Automated verification tests for Phase 2 Authentication & Security."""

from __future__ import annotations

import re
import sqlite3
import tempfile
import unittest
from pathlib import Path

from backend import create_app


def get_csrf_token(html_bytes: bytes) -> str:
    """Parse CSRF token from rendered HTML meta tag or hidden input."""
    text = html_bytes.decode("utf-8", errors="ignore")
    m = re.search(r'name="csrf-token"\s+content="([^"]+)"', text)
    if m:
        return m.group(1)
    m = re.search(r'name="csrf_token"\s+value="([^"]+)"', text)
    return m.group(1) if m else ""


class Phase2AuthenticationTestCase(unittest.TestCase):
    """Covers registration, login, hashing, CSRF, logout, reset, and route guards."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "test_auth.db"
        self.app = create_app(
            "testing",
            config_overrides={"DATABASE_PATH": self.db_path},
        )
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def _register_user(
        self,
        full_name: str = "Harish Kumar",
        email: str = "harish@example.com",
        password: str = "TrafficAI2026",
        confirm_password: str | None = None,
    ):
        page = self.client.get("/signup")
        csrf = get_csrf_token(page.data)
        return self.client.post(
            "/signup",
            data={
                "csrf_token": csrf,
                "full_name": full_name,
                "email": email,
                "password": password,
                "confirm_password": password if confirm_password is None else confirm_password,
            },
            follow_redirects=False,
        )

    def _login_user(
        self,
        email: str = "harish@example.com",
        password: str = "TrafficAI2026",
        remember: bool = False,
        next_url: str = "",
    ):
        page = self.client.get("/login")
        csrf = get_csrf_token(page.data)
        data = {
            "csrf_token": csrf,
            "email": email,
            "password": password,
            "next": next_url,
        }
        if remember:
            data["remember"] = "on"
        return self.client.post("/login", data=data, follow_redirects=False)

    def test_auth_pages_render(self) -> None:
        for route in ("/login", "/signup", "/forgot-password"):
            with self.subTest(route=route):
                resp = self.client.get(route)
                self.assertEqual(resp.status_code, 200)
                self.assertIn(b"SignalIQ", resp.data)
                self.assertTrue(get_csrf_token(resp.data))

    def test_protected_dashboard_routes_and_apis_require_login(self) -> None:
        for route in ("/", "/intersections", "/database", "/settings", "/architecture"):
            with self.subTest(route=route):
                resp = self.client.get(route, follow_redirects=False)
                self.assertEqual(resp.status_code, 302)
                self.assertIn("/login", resp.headers.get("Location", ""))

        # Protected JSON API returns 401 when unauthenticated
        for api_route in ("/api/intersections", "/api/settings", "/api/database/status", "/api/system/logs"):
            with self.subTest(api_route=api_route):
                resp = self.client.get(api_route)
                self.assertEqual(resp.status_code, 401)
                self.assertFalse(resp.get_json()["ok"])

        # Public health endpoint remains accessible
        self.assertEqual(self.client.get("/api/health").status_code, 200)

    def test_successful_registration_hashes_password(self) -> None:
        resp = self._register_user()
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/login", resp.headers["Location"])

        # Verify password is stored hashed with scrypt, NEVER plain text
        conn = sqlite3.connect(str(self.db_path))
        row = conn.execute(
            "SELECT full_name, email, password_hash FROM users WHERE email = ?;",
            ("harish@example.com",),
        ).fetchone()
        conn.close()

        self.assertIsNotNone(row)
        self.assertEqual(row[0], "Harish Kumar")
        self.assertEqual(row[1], "harish@example.com")
        self.assertNotIn("TrafficAI2026", row[2])
        self.assertTrue(row[2].startswith("scrypt:"))

    def test_duplicate_registration_is_rejected(self) -> None:
        first = self._register_user(email="dup@example.com")
        self.assertEqual(first.status_code, 302)

        # Case-insensitive duplicate attempt
        second = self._register_user(email="DUP@Example.COM")
        self.assertEqual(second.status_code, 200)
        self.assertIn(b"already exists", second.data)

    def test_weak_password_and_mismatch_rejected(self) -> None:
        weak = self._register_user(password="simple")
        self.assertEqual(weak.status_code, 200)
        self.assertIn(b"at least 8 characters", weak.data)

        mismatch = self._register_user(password="StrongPass1", confirm_password="Different1")
        self.assertEqual(mismatch.status_code, 200)
        self.assertIn(b"Passwords do not match", mismatch.data)

    def test_login_success_and_dashboard_redirect(self) -> None:
        self._register_user()
        resp = self._login_user(remember=True)
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp.headers["Location"], "/")

        dash = self.client.get("/")
        self.assertEqual(dash.status_code, 200)
        self.assertIn(b"Harish Kumar", dash.data)
        self.assertNotIn(b"scrypt:", dash.data)

        # Remember-me cookie should be marked HttpOnly & SameSite=Lax with expiry
        set_cookie = resp.headers.get("Set-Cookie", "")
        self.assertIn("HttpOnly", set_cookie)
        self.assertIn("SameSite=Lax", set_cookie)
        self.assertIn("Expires=", set_cookie)

    def test_invalid_password_is_rejected(self) -> None:
        self._register_user()
        resp = self._login_user(password="WrongPassword99")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Invalid email address or password.", resp.data)

        # Still locked out of dashboard
        self.assertEqual(self.client.get("/").status_code, 302)

    def test_logout_clears_session_and_blocks_dashboard(self) -> None:
        self._register_user()
        self._login_user()
        dash = self.client.get("/")
        self.assertEqual(dash.status_code, 200)

        csrf = get_csrf_token(dash.data)
        logout = self.client.post("/logout", data={"csrf_token": csrf}, follow_redirects=False)
        self.assertEqual(logout.status_code, 302)
        self.assertIn("/login", logout.headers["Location"])

        # Subsequent dashboard request redirects back to login
        after = self.client.get("/", follow_redirects=False)
        self.assertEqual(after.status_code, 302)
        self.assertIn("/login", after.headers["Location"])

    def test_csrf_protection_rejects_missing_token(self) -> None:
        self.client.get("/login")  # initialize session
        resp = self.client.post(
            "/login",
            data={"email": "harish@example.com", "password": "TrafficAI2026"},
        )
        self.assertEqual(resp.status_code, 403)

    def test_open_redirect_on_next_is_blocked(self) -> None:
        self._register_user()
        resp = self._login_user(next_url="https://evil.example/phish")
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp.headers["Location"], "/")

    def test_forgot_and_single_use_reset_password_flow(self) -> None:
        self._register_user()

        fp_page = self.client.get("/forgot-password")
        fp_csrf = get_csrf_token(fp_page.data)
        fp_resp = self.client.post(
            "/forgot-password",
            data={"csrf_token": fp_csrf, "email": "harish@example.com"},
        )
        self.assertEqual(fp_resp.status_code, 200)
        # Must honestly disclose that no email was sent
        self.assertIn(b"No email will be sent", fp_resp.data)

        match = re.search(rb'href="(/reset-password/[^"]+)"', fp_resp.data)
        self.assertIsNotNone(match)
        reset_path = match.group(1).decode("utf-8")

        # Open reset form & set new password
        reset_page = self.client.get(reset_path)
        self.assertEqual(reset_page.status_code, 200)
        r_csrf = get_csrf_token(reset_page.data)

        reset_submit = self.client.post(
            reset_path,
            data={
                "csrf_token": r_csrf,
                "password": "NewSecurePassword9",
                "confirm_password": "NewSecurePassword9",
            },
            follow_redirects=False,
        )
        self.assertEqual(reset_submit.status_code, 302)
        self.assertIn("/login", reset_submit.headers["Location"])

        # Token is single-use: reusing it must fail with HTTP 400
        reused = self.client.get(reset_path)
        self.assertEqual(reused.status_code, 400)
        self.assertIn(b"Invalid or Expired", reused.data)

        # Old password rejected, new password succeeds
        old_login = self._login_user(password="TrafficAI2026")
        self.assertEqual(old_login.status_code, 200)
        self.assertIn(b"Invalid email address or password.", old_login.data)

        new_login = self._login_user(password="NewSecurePassword9")
        self.assertEqual(new_login.status_code, 302)
        self.assertEqual(new_login.headers["Location"], "/")


if __name__ == "__main__":
    unittest.main()
