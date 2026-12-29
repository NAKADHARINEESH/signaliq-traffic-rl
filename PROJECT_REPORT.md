# PROJECT REPORT
## Reinforcement Learning-Based Adaptive Traffic Signal Optimization (SignalIQ)

---

### 1. Project Abstract

Urban intersections managed by static fixed-time traffic signals suffer from unnecessary waiting times, growing queues, and wasted fuel during asymmetric or fluctuating traffic demand. This project presents **SignalIQ**, a full-stack web-based intelligent traffic signal optimization system powered by **Tabular Q-Learning Reinforcement Learning**, **Python**, **Flask**, **SQLite**, **NumPy**, **HTML5 Canvas**, and **Chart.js**. The system combines secure operator authentication (`scrypt` hashing, CSRF protection, hardened Flask sessions), a collision-free four-way microscopic traffic simulator supporting four vehicle types (cars, buses, trucks, motorcycles), a genuine off-policy Q-Learning agent enforcing strict signal safety invariants, live AI-controlled intersection playback, interactive Chart.js analytics, fair paired-seed Fixed-Time vs. RL benchmarking, and downloadable CSV reports.

---

### 2. Problem Statement

Conventional traffic lights operate on predetermined, cyclic green durations that ignore real-time vehicle queue lengths. When one corridor experiences heavy demand (e.g., rush-hour North–South traffic) while the cross street is nearly empty, fixed-time controllers continue allocating excessive green time to lightly loaded lanes and force vehicles on congested lanes to wait. The problem addressed by this project is to design, implement, and rigorously evaluate an **adaptive, safety-constrained, reinforcement-learning-based signal controller** inside an accessible full-stack operations platform.

---

### 3. Existing System

- **Mechanism:** Fixed-Time cyclic controllers switching strictly on static timers (e.g., 20s N/S green → yellow → all-red → 20s E/W green).
- **Limitations:**
  - Cannot sense or adapt to asymmetric or bursty arrivals.
  - Wastes green time on empty approaches.
  - Lacks real-time queue analytics, waiting-time diagnostics, or experiment persistence.
  - Provides no safe framework for comparing alternative timing policies under identical traffic demand.

---

### 4. Proposed System

The proposed **SignalIQ** system introduces a genuine **Tabular Q-Learning** controller integrated into a modular 4-layer web application:

- **Authenticated Operations Console:** Operator login/signup with `scrypt` password hashing, CSRF tokens, session guards, and a transparent local-demo password reset flow.
- **Four-Way Intersection Simulator:** Decoupled Python/NumPy physics engine modeling North, South, East, and West right-hand lanes with cars, buses, trucks, and motorcycles, leader-following braking, and safe 6-stage signal phases.
- **Q-Learning Adaptive Controller:** Learns optimal phase and green-duration selections (`10s`, `20s`, `30s`) strictly from environment experience while obeying yellow/all-red clearance and anti-starvation constraints.
- **Fair Evaluation & Reporting:** Evaluates Fixed-Time and Q-Learning on identical unseen random seeds and exports reproducible CSV reports.

---

### 5. Objectives

1. Build a modular, maintainable Flask + SQLite architecture ready for extension.
2. Secure all dashboard pages and REST APIs with modern authentication practices.
3. Develop a realistic, collision-free four-way traffic simulation with live Canvas visualization.
4. Implement authentic Tabular Q-Learning from scratch in NumPy (zero hardcoded heuristics).
5. Enforce hard traffic safety invariants (no conflicting greens, mandatory yellow/all-red, max consecutive green cap).
6. Deliver real-time analytics, fair paired-seed comparisons, and exportable CSV reports.

---

### 6. System Architecture

SignalIQ follows a clean **4-layer architecture**:

1. **Presentation Layer (`frontend/`):** Responsive dark smart-city UI (`Inter` + `JetBrains Mono`), Jinja2 templates/macros, HTML5 Canvas vehicle renderer (`simulation_renderer.js`), Fetch API client (`api.js`), and Chart.js 4.4 dashboards.
2. **Backend Web & API Layer (`backend/`):** Flask application factory (`create_app`), Blueprints (`auth`, `main`, `api`), input validators, progressive training coordinator, CSV report generator, and standardized JSON envelopes.
3. **AI & Simulation Core (`ai/`):** Decoupled Python/NumPy modules:
   - `ai/config.py` — validated `RLHyperparameters` dataclass.
   - `ai/interfaces.py` — abstract `TrafficEnvironmentInterface` and `RLAgentInterface`.
   - `ai/environment/traffic_simulation.py` — microscopic Canvas-coupled physics engine.
   - `ai/environment/rl_env.py` — discrete-time RL macro-step environment.
   - `ai/q_learning/agent.py` — Tabular Q-Learning agent with `.npz` persistence.
   - `ai/q_learning/trainer.py` — training loop & paired-seed evaluator.
4. **Persistence Layer (`backend/database/`, `data/`):** SQLite 3 in `WAL` mode with `PRAGMA foreign_keys = ON` and 12 normalized tables, plus compressed `.npz` Q-table artifacts saved under `data/models/`.

---

### 7. Module Descriptions

| Module | Responsibility |
| --- | --- |
| `app.py` / `config.py` | Application entry point and `development` / `testing` / `production` config profiles. |
| `backend/utils/security.py` | CSRF generation/validation, `@login_required`, `@api_login_required`, safe redirects, SHA-256 reset token hashing. |
| `backend/models/user.py` | Parameterized SQLite CRUD for `users` & `password_reset_tokens` using Werkzeug `scrypt`. |
| `backend/models/intersection.py` | CRUD for 4-way/T-junction lane counts and timing bounds. |
| `backend/models/training.py` | Persists `training_sessions`, `training_episodes`, and `q_tables`. |
| `backend/models/comparison.py` | Stores paired Fixed-Time vs. RL benchmarks in `comparison_runs`. |
| `backend/services/simulation_service.py` | Thread-safe per-operator live simulation state management. |
| `backend/services/rl_service.py` | Live progressive training (`start` / `step` / `stop`), model loading, evaluation, and reset. |
| `backend/services/analytics_service.py` | Aggregates live sim + SQLite data for 6 Chart.js panels, benchmarks, and RFC-4180 CSV export. |
| `ai/environment/traffic_simulation.py` | Collision-free 4-way simulator (`dt = 0.1s`, 4 vehicle types, 6-stage signal machine). |
| `ai/environment/rl_env.py` | Discrete-time RL environment with Poisson arrivals, discharge, and safety guards. |
| `ai/q_learning/agent.py` | NumPy Q-table, epsilon-greedy policy, exact Bellman TD(0) update, `.npz` save/load. |
| `ai/q_learning/trainer.py` | Episode training runner and identical-seed Fixed-Time vs. RL evaluator. |

---

### 8. Algorithm Explanation

The agent observes discretized traffic congestion across all four directions and chooses the next safe corridor and green-light duration:

1. **Observe state** \(s = (q_N, q_S, q_E, q_W, p)\).
2. **Determine valid actions** (enforcing anti-starvation if one corridor held green for ≥ 60s).
3. **Select action** \(a\) using ε-greedy policy (explore randomly with probability ε; otherwise choose \(\arg\max_{a'} Q(s, a')\)).
4. **Execute action** in `TrafficSignalRLEnv` (inserting mandatory yellow + all-red clearance when switching phase).
5. **Calculate reward** \(r\) and observe next state \(s'\).
6. **Update Q-table** using the Bellman TD(0) equation.
7. **Decay exploration** \(\varepsilon \leftarrow \max(\varepsilon_{\min}, \varepsilon \cdot d)\) at the end of each episode.
8. **Save learned Q-table** as a compressed `.npz` file and log episode telemetry to SQLite.

---

### 9. Q-Learning Mathematical Explanation

- **State Space:**  
  \(s = (q_N, q_S, q_E, q_W, p)\), where each queue length is discretized into 4 levels (`0: 0–1`, `1: 2–4`, `2: 5–8`, `3: 9+`) and \(p \in \{0: \text{NS\_GREEN}, 1: \text{EW\_GREEN}\}\). Total theoretical state space = \(4^4 \times 2 = 512\) states.

- **Action Space:**  
  \(a \in \{(\text{NS}, 10\text{s}), (\text{NS}, 20\text{s}), (\text{NS}, 30\text{s}), (\text{EW}, 10\text{s}), (\text{EW}, 20\text{s}), (\text{EW}, 30\text{s})\}\).

- **Reward Function:**  
  $$r_t = w_{\text{clear}} \cdot C_t - w_{\text{wait}} \cdot \frac{W_t}{10} - w_{\text{queue}} \cdot \bar{Q}_t - w_{\text{switch}} \cdot \mathbb{1}[\text{switch}]$$  
  Default weights: \(w_{\text{clear}} = 2.0\), \(w_{\text{wait}} = 1.0\), \(w_{\text{queue}} = 0.5\), \(w_{\text{switch}} = 2.0\).

- **Bellman Update Rule:**  
  $$Q(s, a) \leftarrow Q(s, a) + \alpha \Big[ r + \gamma \max_{a' \in A_{\text{valid}}(s')} Q(s', a') - Q(s, a) \Big]$$

- **Exploration Decay:**  
  $$\varepsilon_{k} = \max(\varepsilon_{\min}, \varepsilon_0 \cdot \text{decay}^{k})$$

---

### 10. Database Design (SQLite 3, Schema v3)

12 normalized tables with `PRAGMA foreign_keys = ON` and `WAL` journal mode:

1. `schema_metadata` — tracks schema version (`3`).
2. `users` — operator accounts with unique case-insensitive `email` and `scrypt` `password_hash`.
3. `password_reset_tokens` — SHA-256 hashed single-use expiring reset tokens (`ON DELETE CASCADE`).
4. `intersections` — 4-way/T-junction lanes, saturation flow, and green/yellow/all-red bounds (`CHECK max_green > min_green`).
5. `system_settings` — validated RL hyperparameters and reward weights.
6. `system_logs` — operational audit log (`DEBUG`/`INFO`/`WARNING`/`ERROR`).
7. `training_sessions` — training run headers, hyperparameter snapshots, and status.
8. `training_episodes` — per-episode reward, avg wait, queue length, cleared count, switches, `ε`, and visited states.
9. `q_tables` — metadata index pointing to serialized `data/models/*.npz` artifacts.
10. `simulation_runs` — persisted live simulation snapshots.
11. `simulation_steps` — step-level schema reserved for fine-grained trace persistence.
12. `comparison_runs` — paired Fixed-Time vs. Q-Learning benchmarks with computed percentage improvements.

---

### 11. Software and Hardware Requirements

**Software Requirements:**
- Operating System: Windows 10/11, macOS, or Linux
- Python `3.10+` (verified on Python `3.12.2`)
- Flask `3.1.3`
- NumPy `2.2.4`
- SQLite `3` (bundled with Python)
- Modern Web Browser (Google Chrome, Edge, or Firefox)
- Internet access for optional CDN loading of Google Fonts and Chart.js 4.4.7

**Hardware Requirements:**
- Processor: Dual-core CPU (Intel Core i3 / Ryzen 3 or higher)
- Memory: 4 GB RAM minimum (8 GB recommended)
- Storage: 100 MB free disk space

---

### 12. Testing Documentation

Automated verification lives in `tests/` (`unittest` + Flask test client + isolated temporary SQLite databases):

- `tests/test_phase1.py` — 6 tests covering pages, zero fake data, SQLite integrity, intersection CRUD, validation, settings, and error handlers.
- `tests/test_phase2_auth.py` — 11 tests covering auth page renders, route/API guards, `scrypt` hashing, duplicate rejection, weak password/mismatch rejection, login + Remember Me flags, invalid password, logout, CSRF rejection (`403`), open-redirect blocking, and single-use forgot/reset password flow.
- `tests/test_phase3_simulation.py` — 5 tests covering 6-stage signal safety, red stop / green proceed behavior, 4-direction & 4-vehicle-type spawning with 0 collisions, auth guards, and save/reset API lifecycle.
- `tests/test_phase4_rl.py` — 5 tests covering exact Bellman math, anti-starvation safety cap, `.npz` save/reload bit-exactness, live AI simulation control, and reset/retrain.
- `tests/test_phase5_analytics.py` — 2 tests covering all 10 protected navigation routes, progressive Start/Step/Stop training, paired comparison saving, analytics JSON, and RFC-4180 CSV export.

---

### 13. Results and Limitations

**Measured Sample Run (120 episodes, `rush_hour`, seed `42`, evaluated on 10 unseen paired seeds `9000+`, `360s` per episode):**
- Learned States: `203` | Bellman Updates: `2,209` | Non-Zero Q Entries: `623`
- Episode 1 → Episode 120: Reward `-1621.96` → `-1232.10`, Avg Wait `53.03s` → `41.17s`, `ε` `1.0000` → `0.0500`
- Unseen Paired Evaluation (Q-Learning `ε=0` vs. Fixed-Time `20s` green):
  - Avg Wait Time: `43.61s` vs. `54.29s` (`-19.67%` wait reduction)
  - Avg Queue Length: `45.11` vs. `47.70` (`-5.43%` reduction)
  - Avg Vehicles Cleared / Episode: `315.3` vs. `268.8` (`+46.5` vehicles)
  - Avg Phase Switches: `8.2` vs. `14.0`

**Known Limitations:**
- Single isolated 4-way intersection (no multi-intersection green-wave coordination yet).
- Tabular Q-Learning discretizes queues into 4 levels (`512` states max); very large state spaces would require Deep Q-Networks (DQN).
- Training uses a fast macro-step queue model (`1s` resolution) while live visualization uses a microscopic Canvas engine (`dt=0.1s`), so exact wait-time magnitudes differ between offline evaluation and live playback.
- Outbound email (SMTP) is intentionally unconfigured for local demonstration; password reset displays a clearly labeled single-use local demo link in dev mode only.
- In-memory live simulation state (`_SIMULATIONS`) resets if the Flask server restarts (saved snapshots, trained models, and benchmarks persist permanently in SQLite and `data/models/`).
- Chart.js and Google Fonts load from CDN (require internet access in the browser).

---

### 14. Future Enhancements

- Deep Q-Network (DQN) / Double-DQN agents for continuous queue & speed state vectors.
- Multi-intersection corridor coordination (green-wave synchronization across connected nodes).
- Dedicated turning lanes (left/right arrows) and pedestrian crossing signal phases.
- Emergency vehicle preemption (ambulance/fire truck priority).
- Real SMTP email integration and Gunicorn/PostgreSQL production deployment.

---

### 15. Conclusion

SignalIQ successfully demonstrates an end-to-end, security-hardened, full-stack Reinforcement Learning solution for adaptive traffic signal control. By enforcing strict traffic safety invariants, avoiding synthetic/mock AI results, persisting real training and evaluation records in SQLite, and providing a transparent side-by-side comparison framework, the project provides a reliable, reproducible, and evaluator-ready foundation for intelligent transportation systems research.
