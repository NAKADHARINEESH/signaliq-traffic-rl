"""Automated verification tests for Phase 5 Analytics, Comparison, Reports & Progressive Training."""

from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

from backend import create_app
from backend.models.user import create_user
from backend.services.simulation_service import clear_user_simulation


def extract_csrf(html_bytes: bytes) -> str:
    text = html_bytes.decode("utf-8", errors="ignore")
    m = re.search(r'name="csrf-token"\s+content="([^"]+)"', text)
    if m:
        return m.group(1)
    m = re.search(r'name="csrf_token"\s+value="([^"]+)"', text)
    return m.group(1) if m else ""


class Phase5DashboardAnalyticsTestCase(unittest.TestCase):
    """Covers progressive Start/Stop training, Analytics, Comparison, Reports & CSV."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "test_phase5.db"
        self.app = create_app("testing", config_overrides={"DATABASE_PATH": self.db_path})
        self.client = self.app.test_client()

        with self.app.app_context():
            user = create_user("Dashboard User", "dash@signaliq.test", "StrongPass1")
            self.user_id = int(user["id"])

    def tearDown(self) -> None:
        clear_user_simulation(self.user_id)
        self._tmpdir.cleanup()

    def _login(self) -> dict[str, str]:
        page = self.client.get("/login")
        self.client.post(
            "/login",
            data={
                "csrf_token": extract_csrf(page.data),
                "email": "dash@signaliq.test",
                "password": "StrongPass1",
            },
        )
        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        return {"X-CSRF-Token": extract_csrf(home.data)}

    def test_all_navigation_pages_require_auth_and_render_when_signed_in(self) -> None:
        routes = (
            "/",
            "/simulation",
            "/rl-training",
            "/analytics",
            "/comparison",
            "/reports",
            "/intersections",
            "/database",
            "/settings",
            "/architecture",
        )
        # Unauthenticated redirects to /login
        for route in routes:
            with self.subTest(unauth_route=route):
                resp = self.client.get(route, follow_redirects=False)
                self.assertEqual(resp.status_code, 302)
                self.assertIn("/login", resp.headers.get("Location", ""))

        # Authenticated renders 200 cleanly on every link
        self._login()
        for route in routes:
            with self.subTest(auth_route=route):
                resp = self.client.get(route)
                self.assertEqual(resp.status_code, 200)
                self.assertIn(b"Traffic Analytics", resp.data)
                self.assertIn(b"Performance Comparison", resp.data)
                self.assertIn(b"Reports", resp.data)
                self.assertIn(b"Logout", resp.data)

    def test_progressive_training_stop_comparison_analytics_and_csv(self) -> None:
        headers = self._login()

        # 1. Start progressive live training (30 episodes)
        start = self.client.post(
            "/api/rl/train/start",
            headers=headers,
            json={"scenario": "rush_hour", "episodes": 30, "alpha": 0.2, "gamma": 0.9, "seed": 42},
        )
        self.assertEqual(start.status_code, 200)

        # Step two batches of 6 episodes (12 completed)
        s1 = self.client.post("/api/rl/train/step", headers=headers, json={"batch_size": 6})
        s2 = self.client.post("/api/rl/train/step", headers=headers, json={"batch_size": 6})
        self.assertEqual(s1.status_code, 200)
        self.assertEqual(s2.get_json()["data"]["completed"], 12)
        self.assertAlmostEqual(s2.get_json()["data"]["progress_pct"], 40.0, places=1)

        # Stop training early and confirm partial model is persisted cleanly
        stop = self.client.post("/api/rl/train/stop", headers=headers, json={})
        self.assertEqual(stop.status_code, 200)
        self.assertTrue(stop.get_json()["data"]["stopped"])
        self.assertEqual(stop.get_json()["data"]["completed"], 12)
        self.assertIsNotNone(stop.get_json()["data"]["artifact"])

        # 2. Run a fair paired-seed comparison benchmark
        cmp_resp = self.client.post(
            "/api/comparison/run",
            headers=headers,
            json={
                "scenario": "rush_hour",
                "episodes": 4,
                "episode_duration_sec": 240,
                "fixed_green_sec": 20,
                "base_seed": 9000,
            },
        )
        self.assertEqual(cmp_resp.status_code, 201)
        saved_cmp = cmp_resp.get_json()["data"]["saved"]
        self.assertIn("wait_improvement_pct", saved_cmp)
        self.assertIn("queue_improvement_pct", saved_cmp)
        self.assertIn("throughput_improvement_pct", saved_cmp)
        self.assertGreater(saved_cmp["rl_total_cleared"], 0)
        self.assertGreater(saved_cmp["fx_total_cleared"], 0)

        # 3. Verify Analytics API returns strictly real data
        analytics = self.client.get("/api/analytics/data").get_json()["data"]
        self.assertTrue(analytics["training"]["has_model"])
        self.assertEqual(len(analytics["training"]["episodes"]), 12)
        self.assertEqual(len(analytics["training"]["throughput_series"]), 12)
        self.assertIsNotNone(analytics["latest_comparison"])

        # 4. Verify CSV report export downloads cleanly with all 3 sections
        csv_resp = self.client.get("/api/reports/export.csv")
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn("text/csv", csv_resp.headers.get("Content-Type", ""))
        self.assertIn("attachment", csv_resp.headers.get("Content-Disposition", ""))
        csv_text = csv_resp.data.decode("utf-8")
        self.assertIn("SECTION 1: SAVED SIMULATION RUNS", csv_text)
        self.assertIn("SECTION 2: Q-LEARNING TRAINING SESSIONS", csv_text)
        self.assertIn("SECTION 3: PERFORMANCE COMPARISONS", csv_text)
        self.assertIn("rush_hour", csv_text)


if __name__ == "__main__":
    unittest.main()
