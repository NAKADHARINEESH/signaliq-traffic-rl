"""Automated verification tests for Phase 3 Four-Way Traffic Simulation."""

from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

from ai.environment.traffic_simulation import (
    DIRECTIONS,
    STOP_LINE_S,
    VEHICLE_TYPES,
    SimulationConfig,
    TrafficSimulation,
    Vehicle,
)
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


class Phase3SimulationEngineTestCase(unittest.TestCase):
    """Tests physics engine invariants independent of Flask/UI."""

    def test_signal_safety_and_transitions(self) -> None:
        sim = TrafficSimulation(
            SimulationConfig(green_sec=6.0, yellow_sec=2.0, all_red_sec=1.0, dt=0.1, seed=7)
        )
        seen_phases: list[str] = [sim.current_phase_spec()["name"]]

        # Run 220 ticks = 22.0s (covers more than 1 full 6-stage cycle of 18s)
        for _ in range(220):
            state = sim.step(1)
            sigs = state["signals"]
            ns_active = sigs["north"] in ("green", "yellow") or sigs["south"] in ("green", "yellow")
            ew_active = sigs["east"] in ("green", "yellow") or sigs["west"] in ("green", "yellow")
            # Safety invariant: conflicting approaches must NEVER be green/yellow together
            self.assertFalse(ns_active and ew_active, f"Conflicting signals: {sigs}")

            phase_name = state["phase"]["name"]
            if phase_name != seen_phases[-1]:
                seen_phases.append(phase_name)

        expected_cycle = [
            "NS_GREEN",
            "NS_YELLOW",
            "ALL_RED_TO_EW",
            "EW_GREEN",
            "EW_YELLOW",
            "ALL_RED_TO_NS",
            "NS_GREEN",
        ]
        self.assertEqual(seen_phases[:7], expected_cycle)

    def test_vehicles_stop_at_red_and_proceed_on_green(self) -> None:
        sim = TrafficSimulation(
            SimulationConfig(density="low", green_sec=12.0, yellow_sec=3.0, all_red_sec=2.0, dt=0.1)
        )
        # Place an eastbound vehicle approaching a RED light (phase 0 = NS_GREEN, EW = RED)
        v = Vehicle(
            id=999,
            direction="east",
            lane=0,
            vehicle_type="car",
            color="#38bdf8",
            length=34.0,
            width=18.0,
            max_speed=118.0,
            accel=96.0,
            decel=150.0,
            safe_gap=14.0,
            s=280.0,
            speed=90.0,
        )
        sim.lanes[("east", 0)].append(v)

        # Advance 50 ticks (5.0s) while East stays RED
        for _ in range(50):
            sim._advance_signals(0.1)
            sim._advance_vehicles(0.1)
            self.assertLessEqual(v.s, STOP_LINE_S + 0.01, "Vehicle crossed red stop line!")

        self.assertTrue(v.waiting)
        self.assertAlmostEqual(v.speed, 0.0, places=2)
        self.assertGreater(v.wait_time, 1.0)

        # Force phase to EW_GREEN (index 3) and confirm vehicle proceeds across stop line
        sim.phase_index = 3
        sim.phase_elapsed = 0.0
        for _ in range(30):
            sim._advance_vehicles(0.1)
        self.assertGreater(v.s, STOP_LINE_S + 50.0, "Vehicle failed to proceed on green!")
        self.assertFalse(v.waiting)

    def test_all_four_directions_vehicle_types_and_zero_collisions(self) -> None:
        sim = TrafficSimulation(
            SimulationConfig(
                density="rush_hour",
                green_sec=8.0,
                yellow_sec=2.5,
                all_red_sec=1.5,
                dt=0.1,
                seed=123,
            )
        )
        for _ in range(1200):  # 120 simulated seconds under rush hour
            sim.step(1)
            self.assertEqual(sim.detect_collisions(), 0, "Collision detected in lane!")

        metrics = sim.get_state()["metrics"]
        for d in DIRECTIONS:
            self.assertGreater(metrics["spawned_by_dir"][d], 0, f"No vehicles spawned from {d}")
            self.assertGreater(metrics["cleared_by_dir"][d], 0, f"No vehicles cleared from {d}")

        for vt in VEHICLE_TYPES:
            self.assertGreater(metrics["spawned_by_type"][vt], 0, f"Vehicle type {vt} never spawned")

        self.assertGreater(metrics["avg_wait_time_sec"], 0.0)


class Phase3SimulationAPITestCase(unittest.TestCase):
    """Tests protected /simulation page and REST API lifecycle."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "test_sim.db"
        self.app = create_app("testing", config_overrides={"DATABASE_PATH": self.db_path})
        self.client = self.app.test_client()

        with self.app.app_context():
            user = create_user("Sim Operator", "sim@signaliq.test", "StrongPass1")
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
                "email": "sim@signaliq.test",
                "password": "StrongPass1",
            },
        )
        sim_page = self.client.get("/simulation")
        self.assertEqual(sim_page.status_code, 200)
        self.assertIn(b"Fixed-Time Baseline Controller", sim_page.data)
        return {"X-CSRF-Token": extract_csrf(sim_page.data)}

    def test_simulation_requires_auth(self) -> None:
        self.assertEqual(self.client.get("/simulation").status_code, 302)
        self.assertEqual(self.client.get("/api/simulation/state").status_code, 401)

    def test_simulation_api_lifecycle_and_save(self) -> None:
        headers = self._login()

        # Start
        start = self.client.post(
            "/api/simulation/start",
            headers=headers,
            json={"density": "high", "green_sec": 10},
        )
        self.assertEqual(start.status_code, 200)
        self.assertTrue(start.get_json()["data"]["running"])
        self.assertEqual(start.get_json()["data"]["controller"], "fixed_time")

        # Step forward several times
        for _ in range(10):
            step = self.client.post("/api/simulation/step", headers=headers, json={"steps": 5})
            self.assertEqual(step.status_code, 200)

        state = step.get_json()["data"]
        self.assertEqual(state["step_count"], 50)
        self.assertAlmostEqual(state["sim_time_sec"], 5.0, places=1)

        # Pause
        pause = self.client.post("/api/simulation/pause", headers=headers)
        self.assertEqual(pause.status_code, 200)
        self.assertFalse(pause.get_json()["data"]["running"])

        # Save snapshot into SQLite
        save = self.client.post("/api/simulation/save", headers=headers, json={})
        self.assertEqual(save.status_code, 201)
        self.assertEqual(save.get_json()["data"]["saved"]["controller_type"], "fixed_time")

        # Reset
        reset = self.client.post("/api/simulation/reset", headers=headers, json={"density": "low"})
        self.assertEqual(reset.status_code, 200)
        rstate = reset.get_json()["data"]
        self.assertEqual(rstate["step_count"], 0)
        self.assertEqual(rstate["sim_time_sec"], 0.0)
        self.assertEqual(rstate["metrics"]["total_active"], 0)
        self.assertEqual(rstate["config"]["density"], "low")


if __name__ == "__main__":
    unittest.main()
