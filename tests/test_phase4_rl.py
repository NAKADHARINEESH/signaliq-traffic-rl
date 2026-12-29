"""Automated verification tests for Phase 4 Genuine Tabular Q-Learning."""

from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

import numpy as np

from ai.config import RLHyperparameters
from ai.environment.rl_env import RL_ACTIONS, RLEnvConfig, TrafficSignalRLEnv
from ai.q_learning.agent import QLearningAgent
from ai.q_learning.trainer import evaluate_policy_vs_fixed, train_q_learning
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


class Phase4QLearningCoreTestCase(unittest.TestCase):
    """Verifies exact Bellman math, safety bounds, persistence & policy learning."""

    def test_exact_bellman_q_update_equation(self) -> None:
        params = RLHyperparameters(alpha=0.2, gamma=0.9, epsilon_start=0.0, epsilon_end=0.0, epsilon_decay=0.99)
        agent = QLearningAgent(num_actions=6, params=params, seed=1)

        s = (2, 2, 0, 0, 0)
        s_next = (1, 1, 1, 0, 0)
        # Seed known next-state Q-value to verify exact Bellman formula
        agent._ensure_state(s_next)[3] = 10.0

        td_err = agent.update(s, action=1, reward=5.0, next_state=s_next, next_valid_actions=[0, 1, 2, 3, 4, 5], done=False)
        # Expected: target = 5.0 + 0.9 * 10.0 = 14.0; Q_new = 0.0 + 0.2 * (14.0 - 0.0) = 2.8
        self.assertAlmostEqual(td_err, 14.0, places=6)
        self.assertAlmostEqual(agent.get_q_values(s)[1], 2.8, places=6)
        self.assertEqual(agent.total_updates, 1)

    def test_anti_starvation_safety_enforces_switch(self) -> None:
        env = TrafficSignalRLEnv(RLEnvConfig(scenario="rush_hour", max_consecutive_green_sec=60))
        env.reset(seed=5)
        env.step(2)  # NS 30s
        env.step(2)  # NS 30s -> consecutive = 60s
        allowed = env.valid_actions()
        # Only EW actions (3, 4, 5) must be allowed once cap reached
        self.assertTrue(all(RL_ACTIONS[a][0] == 1 for a in allowed))
        self.assertEqual(allowed, [3, 4, 5])

    def test_training_updates_q_table_and_persists_npz(self) -> None:
        params = RLHyperparameters(
            alpha=0.2, gamma=0.9, epsilon_start=1.0, epsilon_end=0.05, epsilon_decay=0.92, episodes=30
        )
        env_cfg = RLEnvConfig(scenario="rush_hour", episode_duration_sec=240)
        res = train_q_learning(params=params, env_config=env_cfg, episodes=30, seed=42)
        agent: QLearningAgent = res["agent"]

        self.assertEqual(len(res["episodes"]), 30)
        self.assertGreater(len(agent.q_table), 10)
        self.assertGreater(agent.total_updates, 100)
        self.assertLess(agent.epsilon, 1.0)
        self.assertGreater(res["q_summary"]["non_zero_entries"], 0)
        self.assertIsNotNone(res["first_update_trace"])
        self.assertIsNotNone(res["last_update_trace"])

        # Save & reload into a fresh agent and verify exact numerical match
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "test_qtable.npz"
            agent.save(p)
            reloaded = QLearningAgent(num_actions=6)
            reloaded.load(p)
            self.assertEqual(len(reloaded.q_table), len(agent.q_table))
            self.assertEqual(reloaded.total_updates, agent.total_updates)
            sample_state = next(iter(agent.q_table.keys()))
            np.testing.assert_allclose(reloaded.get_q_values(sample_state), agent.get_q_values(sample_state))

        # Policy evaluation runs cleanly on unseen seeds, is deterministic & read-only
        q_count_before = len(agent.q_table)
        eval_res_1 = evaluate_policy_vs_fixed(agent, env_cfg, episodes=3, base_seed=5000)
        eval_res_2 = evaluate_policy_vs_fixed(agent, env_cfg, episodes=3, base_seed=5000)
        self.assertEqual(len(agent.q_table), q_count_before, "Evaluation mutated q_table!")
        self.assertEqual(eval_res_1["q_learning"], eval_res_2["q_learning"])
        self.assertEqual(eval_res_1["fixed_time"], eval_res_2["fixed_time"])


class Phase4RLIntegrationAPITestCase(unittest.TestCase):
    """Verifies /rl-training, /api/rl/*, live AI control on /simulation, and reset."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "test_rl.db"
        self.app = create_app("testing", config_overrides={"DATABASE_PATH": self.db_path})
        self.client = self.app.test_client()

        with self.app.app_context():
            user = create_user("RL Engineer", "rl@signaliq.test", "StrongPass1")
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
                "email": "rl@signaliq.test",
                "password": "StrongPass1",
            },
        )
        rl_page = self.client.get("/rl-training")
        self.assertEqual(rl_page.status_code, 200)
        self.assertIn(b"Training Results", rl_page.data)
        return {"X-CSRF-Token": extract_csrf(rl_page.data)}

    def test_rl_routes_require_auth(self) -> None:
        self.assertEqual(self.client.get("/rl-training").status_code, 302)
        self.assertEqual(self.client.get("/api/rl/status").status_code, 401)

    def test_full_train_evaluate_live_ai_and_reset_cycle(self) -> None:
        headers = self._login()

        # Before training: enabling Q-Learning controller MUST fail cleanly
        refused = self.client.post(
            "/api/simulation/controller",
            headers=headers,
            json={"mode": "q_learning"},
        )
        self.assertEqual(refused.status_code, 400)

        # Train real Q-Learning agent
        train_resp = self.client.post(
            "/api/rl/train",
            headers=headers,
            json={
                "scenario": "rush_hour",
                "episodes": 35,
                "alpha": 0.2,
                "gamma": 0.9,
                "epsilon_start": 1.0,
                "epsilon_end": 0.05,
                "epsilon_decay": 0.93,
                "seed": 42,
            },
        )
        self.assertEqual(train_resp.status_code, 201)
        tdata = train_resp.get_json()["data"]
        self.assertEqual(len(tdata["episodes"]), 35)
        self.assertGreater(tdata["q_summary"]["state_count"], 5)

        # Evaluate trained agent vs Fixed-Time
        eval_resp = self.client.post(
            "/api/rl/evaluate",
            headers=headers,
            json={"scenario": "rush_hour", "episodes": 4, "base_seed": 9100},
        )
        self.assertEqual(eval_resp.status_code, 200)
        self.assertIn("comparison", eval_resp.get_json()["data"])

        # Attach trained Q-Learning agent to LIVE simulation!
        ctrl_resp = self.client.post(
            "/api/simulation/controller",
            headers=headers,
            json={"mode": "q_learning"},
        )
        self.assertEqual(ctrl_resp.status_code, 200)
        self.assertEqual(ctrl_resp.get_json()["data"]["controller"], "q_learning")

        # Start and run enough steps (~40s = 400 ticks) so agent makes real live decisions!
        self.client.post("/api/simulation/start", headers=headers, json={"density": "rush_hour", "green_sec": 10})
        for _ in range(40):
            step_resp = self.client.post("/api/simulation/step", headers=headers, json={"steps": 10})
            self.assertEqual(step_resp.status_code, 200)

        sim_state = step_resp.get_json()["data"]
        self.assertEqual(sim_state["controller"], "q_learning")
        self.assertGreater(sim_state["ai_decision_count"], 0)
        self.assertIsNotNone(sim_state["ai_decision"])
        self.assertEqual(len(sim_state["ai_decision"]["q_values"]), 6)

        # Reset & retrain clears artifacts and reverts simulation to fixed_time safely
        reset_resp = self.client.post("/api/rl/reset", headers=headers, json={})
        self.assertEqual(reset_resp.status_code, 200)
        st_after = self.client.get("/api/rl/status").get_json()["data"]
        self.assertFalse(st_after["has_trained_model"])
        sim_after = self.client.get("/api/simulation/state").get_json()["data"]
        self.assertEqual(sim_after["controller"], "fixed_time")


if __name__ == "__main__":
    unittest.main()
