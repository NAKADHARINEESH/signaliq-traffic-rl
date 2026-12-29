"""Automated verification tests for Phase 1 Foundation & Architecture."""

from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

from ai.config import RLHyperparameters
from backend import create_app
from backend.models.user import create_user


def extract_csrf(html_bytes: bytes) -> str:
    """Extract CSRF token from meta tag or hidden input."""
    text = html_bytes.decode("utf-8", errors="ignore")
    m = re.search(r'name="csrf-token"\s+content="([^"]+)"', text)
    if m:
        return m.group(1)
    m = re.search(r'name="csrf_token"\s+value="([^"]+)"', text)
    return m.group(1) if m else ""


class Phase1FoundationTestCase(unittest.TestCase):
    """Verifies app factory, SQLite schema, REST APIs, pages, and AI contracts."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "test_signaliq.db"
        self.app = create_app(
            "testing",
            config_overrides={"DATABASE_PATH": self.db_path},
        )
        self.client = self.app.test_client()

        # Create & authenticate an operator so protected Phase 1 routes are tested
        with self.app.app_context():
            create_user("Test Operator", "operator@signaliq.test", "StrongPass1")

        login_page = self.client.get("/login")
        csrf = extract_csrf(login_page.data)
        self.client.post(
            "/login",
            data={
                "csrf_token": csrf,
                "email": "operator@signaliq.test",
                "password": "StrongPass1",
            },
        )
        overview_page = self.client.get("/")
        self.csrf_headers = {"X-CSRF-Token": extract_csrf(overview_page.data)}

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def test_all_web_pages_render(self) -> None:
        for route in ("/", "/intersections", "/database", "/settings", "/architecture"):
            with self.subTest(route=route):
                resp = self.client.get(route)
                self.assertEqual(resp.status_code, 200)
                self.assertIn(b"SignalIQ", resp.data)

    def test_health_and_zero_fake_ai_data(self) -> None:
        resp = self.client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        payload = resp.get_json()
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["database"]["table_count"], 12)
        self.assertTrue(payload["data"]["database"]["connected"])

        counts = payload["data"]["pipeline_counts"]
        self.assertEqual(counts["training_sessions"], 0)
        self.assertEqual(counts["training_episodes"], 0)
        self.assertEqual(counts["q_tables"], 0)
        self.assertEqual(counts["simulation_runs"], 0)
        self.assertEqual(counts["simulation_steps"], 0)

    def test_database_integrity_check_passes(self) -> None:
        resp = self.client.post("/api/database/integrity-check", headers=self.csrf_headers)
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()["data"]
        self.assertTrue(data["healthy"])
        self.assertEqual(data["integrity_messages"], ["ok"])
        self.assertEqual(data["foreign_key_violations"], 0)

    def test_intersection_crud_and_validation(self) -> None:
        # Invalid timing bounds should fail
        bad = self.client.post(
            "/api/intersections",
            headers=self.csrf_headers,
            json={
                "code": "INT-BAD-01",
                "name": "Invalid Test Crossing",
                "intersection_type": "four_way",
                "lanes_north": 2,
                "lanes_south": 2,
                "lanes_east": 2,
                "lanes_west": 2,
                "approach_length_m": 200,
                "saturation_flow_veh_per_min": 18,
                "min_green_sec": 40,
                "max_green_sec": 30,
                "yellow_sec": 3,
                "all_red_sec": 2,
            },
        )
        self.assertEqual(bad.status_code, 400)
        self.assertIn("max_green_sec", bad.get_json()["errors"])

        # Valid creation
        create = self.client.post(
            "/api/intersections",
            headers=self.csrf_headers,
            json={
                "code": "INT-NORTH-02",
                "name": "North Plaza & Civic Drive",
                "intersection_type": "four_way",
                "description": "High-capacity arterial test node",
                "lanes_north": 3,
                "lanes_south": 3,
                "lanes_east": 2,
                "lanes_west": 2,
                "approach_length_m": 300,
                "saturation_flow_veh_per_min": 24,
                "min_green_sec": 12,
                "max_green_sec": 75,
                "yellow_sec": 3,
                "all_red_sec": 2,
                "is_active": False,
            },
        )
        self.assertEqual(create.status_code, 201)
        new_id = create.get_json()["data"]["id"]

        # Duplicate code rejected
        dup = self.client.post(
            "/api/intersections",
            headers=self.csrf_headers,
            json={
                "code": "INT-NORTH-02",
                "name": "Duplicate Node",
                "intersection_type": "four_way",
                "lanes_north": 2,
                "lanes_south": 2,
                "lanes_east": 2,
                "lanes_west": 2,
                "approach_length_m": 200,
                "saturation_flow_veh_per_min": 18,
                "min_green_sec": 10,
                "max_green_sec": 60,
                "yellow_sec": 3,
                "all_red_sec": 2,
            },
        )
        self.assertEqual(dup.status_code, 409)

        # Activate & update
        act = self.client.post(f"/api/intersections/{new_id}/activate", headers=self.csrf_headers)
        self.assertEqual(act.status_code, 200)
        self.assertTrue(act.get_json()["data"]["is_active"])

        upd = self.client.put(
            f"/api/intersections/{new_id}",
            headers=self.csrf_headers,
            json={
                "code": "INT-NORTH-02",
                "name": "North Plaza & Civic Drive (Updated)",
                "intersection_type": "four_way",
                "description": "Updated",
                "lanes_north": 4,
                "lanes_south": 3,
                "lanes_east": 2,
                "lanes_west": 2,
                "approach_length_m": 320,
                "saturation_flow_veh_per_min": 26,
                "min_green_sec": 15,
                "max_green_sec": 80,
                "yellow_sec": 4,
                "all_red_sec": 2,
                "is_active": True,
            },
        )
        self.assertEqual(upd.status_code, 200)
        self.assertEqual(upd.get_json()["data"]["total_lanes"], 11)

        # Delete returns to single baseline profile
        delete = self.client.delete(f"/api/intersections/{new_id}", headers=self.csrf_headers)
        self.assertEqual(delete.status_code, 200)

        # Deleting the last remaining profile is blocked
        remaining = self.client.get("/api/intersections").get_json()["data"]
        self.assertEqual(len(remaining), 1)
        last_del = self.client.delete(
            f"/api/intersections/{remaining[0]['id']}",
            headers=self.csrf_headers,
        )
        self.assertEqual(last_del.status_code, 409)

    def test_settings_validation_and_ai_config_contract(self) -> None:
        # Cross-field validation: epsilon_end > epsilon_start
        bad = self.client.put(
            "/api/settings",
            headers=self.csrf_headers,
            json={"rl_epsilon_start": "0.2", "rl_epsilon_end": "0.4"},
        )
        self.assertEqual(bad.status_code, 400)
        self.assertIn("rl_epsilon_end", bad.get_json()["errors"])

        # Valid update
        ok = self.client.put(
            "/api/settings",
            headers=self.csrf_headers,
            json={"rl_alpha": "0.15", "rl_gamma": "0.92", "rl_default_episodes": "300"},
        )
        self.assertEqual(ok.status_code, 200)
        settings_map = {s["key"]: s["typed_value"] for s in ok.get_json()["data"]}
        hp = RLHyperparameters.from_settings_map(settings_map)
        self.assertAlmostEqual(hp.alpha, 0.15)
        self.assertAlmostEqual(hp.gamma, 0.92)
        self.assertEqual(hp.episodes, 300)

        # Direct AI contract validation rejects invalid alpha
        with self.assertRaises(ValueError):
            RLHyperparameters(alpha=1.5)

    def test_error_handlers_and_audit_logs(self) -> None:
        html_404 = self.client.get("/nonexistent-page")
        self.assertEqual(html_404.status_code, 404)
        self.assertIn(b"404", html_404.data)

        json_404 = self.client.get("/api/nonexistent")
        self.assertEqual(json_404.status_code, 404)
        self.assertFalse(json_404.get_json()["ok"])

        logs_resp = self.client.get("/api/system/logs?level=INFO")
        self.assertEqual(logs_resp.status_code, 200)
        self.assertGreaterEqual(len(logs_resp.get_json()["data"]), 1)


if __name__ == "__main__":
    unittest.main()
