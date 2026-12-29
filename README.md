# SignalIQ — Reinforcement Learning-Based Adaptive Traffic Signal Optimization

A complete, modular, final-year Computer Science project delivering an authenticated smart-city traffic operations platform powered by **Tabular Q-Learning (NumPy)**, **Flask**, **SQLite**, **HTML5 Canvas**, and **Chart.js**.

> **Project Status:** **All 6 Phases Completed (`v6.0.0-final`)**  
> Verified by **29 automated tests**, Python bytecode compilation, template/endpoint audits, DOM ID cross-checks, and live startup tests. See [PROJECT_REPORT.md](PROJECT_REPORT.md) for the complete 16-section academic report.

---

## Implemented Features

1. **Modular Foundation & SQLite Database (Phase 1)**
   - Flask application factory (`create_app`) separating web routes, REST APIs, services, repositories, AI modules, and frontend assets.
   - 12-table normalized SQLite schema (`WAL` mode + enforced foreign keys), auto-initialized on startup with live `PRAGMA integrity_check` and audit logs.
   - Intersection topology CRUD (`/intersections`) and validated RL hyperparameter settings (`/settings`).

2. **Authentication & Security (Phase 2)**
   - Split-screen dark smart-city **Login**, **Signup**, **Forgot Password**, and **Reset Password** pages.
   - Werkzeug **`scrypt`** password hashing (never stores plain text), duplicate email rejection (case-insensitive), `HttpOnly` + `SameSite=Lax` Flask sessions, CSRF protection on all state-changing forms/APIs, open-redirect blocking, and honest local-demo single-use reset tokens (SHA-256 hashed, 15-minute expiry).
   - All dashboard routes redirect unauthenticated users to `/login`; protected APIs return `401 Unauthorized`.

3. **Four-Way Traffic Intersection Simulation (Phase 3)**
   - Decoupled Python/NumPy physics engine (`ai/environment/traffic_simulation.py`) with smooth HTML5 Canvas renderer (`simulation_renderer.js`).
   - North, South, East, West right-hand lanes with **Cars, Buses, Trucks, and Motorcycles**.
   - Collision-free car-following braking, 6-stage signal phase machine (`NS_GREEN` → `NS_YELLOW` → `ALL_RED` → `EW_GREEN` → `EW_YELLOW` → `ALL_RED`), `Start / Pause / Resume / Reset / Save Snapshot`, speed (`0.5×–4×`), density presets, and live Chart.js queue trend.

4. **Genuine Tabular Q-Learning RL (Phase 4)**
   - Standard Bellman TD(0) update: `Q(s,a) ← Q(s,a) + α [ r + γ · max Q(s',a') − Q(s,a) ]`.
   - Discretized state `(q_N, q_S, q_E, q_W, phase)`, safe 6-action space (`NS/EW` × `10s/20s/30s`), anti-starvation cap (`60s`), and multi-objective reward function.
   - Compressed `.npz` Q-table save/load persistence (`data/models/*.npz`), progressive **Start / Stop / Reset Training**, Bellman update proof trace, Q-table inspector, and **live AI control mode** inside `/simulation`.

5. **Dashboard, Analytics, Fair Comparison & Reports (Phase 5)**
   - Live operational overview KPIs connected to real simulation + SQLite data.
   - 6 interactive Chart.js panels on `/analytics` with zero fake data.
   - Paired-seed **Fixed-Time vs. Q-Learning** benchmark runner on `/comparison` persisted in SQLite `comparison_runs`.
   - Printable **Reports** page (`/reports`) with downloadable RFC-4180 **CSV export** (`/api/reports/export.csv`).

6. **Testing, Bug Fixing & Final Delivery (Phase 6)**
   - Fixed CSRF extraction readability in `backend/utils/security.py`, replaced inline grid in `/comparison` with responsive `.cmp-form-grid`, fixed mobile width on Overview hero runtime panel, updated phase copy, and authored complete academic report (`PROJECT_REPORT.md`).

---

## Complete Folder Structure

```text
project harish/
├── app.py                          # Flask entry point
├── config.py                       # Environment configs (dev / testing / prod)
├── requirements.txt                # Pinned Python dependencies
├── README.md                       # Setup, run & demo documentation
├── PROJECT_REPORT.md               # 16-section academic project report
├── .env.example                    # Example environment variables
├── .gitignore                      # Git ignore rules
├── ai/
│   ├── __init__.py
│   ├── config.py                   # Validated RLHyperparameters dataclass
│   ├── interfaces.py               # Environment & Agent ABC contracts
│   ├── environment/
│   │   ├── __init__.py
│   │   ├── traffic_simulation.py   # 4-way collision-free Canvas sim engine
│   │   └── rl_env.py               # Discrete-time Q-Learning environment
│   └── q_learning/
│       ├── __init__.py
│       ├── agent.py                # Tabular Q-Learning agent (.npz persistence)
│       └── trainer.py              # Training loop & paired-seed evaluator
├── backend/
│   ├── __init__.py                 # Flask create_app() factory
│   ├── database/
│   │   ├── db.py                   # SQLite connection & live inspection
│   │   ├── schema.py               # 12-table normalized schema (v3)
│   │   └── seed.py                 # Idempotent baseline seeding
│   ├── models/
│   │   ├── user.py                 # scrypt auth & reset tokens
│   │   ├── intersection.py         # Intersection CRUD
│   │   ├── settings.py             # RL hyperparameters & reward weights
│   │   ├── simulation.py           # Simulation snapshots & counts
│   │   ├── training.py             # Training sessions, episodes & q_tables
│   │   ├── comparison.py           # Paired Fixed-Time vs RL benchmarks
│   │   └── system_log.py           # Audit logging
│   ├── routes/
│   │   ├── auth.py                 # /login, /signup, /forgot-password, /reset-password, /logout
│   │   ├── main.py                 # 10 protected web dashboard routes
│   │   └── api.py                  # Protected JSON REST APIs + CSV export
│   ├── services/
│   │   ├── auth_service.py         # Auth validation & password policy
│   │   ├── simulation_service.py   # Per-operator simulation manager
│   │   ├── rl_service.py           # Progressive training & model loading
│   │   ├── analytics_service.py    # Real Chart.js analytics, benchmarks & CSV
│   │   ├── system_service.py       # Runtime health & overview aggregation
│   │   └── validators.py           # Input & cross-field RL validation
│   └── utils/
│       ├── constants.py            # Metadata, defaults, roadmap, RL spec
│       ├── responses.py            # JSON envelope helpers
│       └── security.py             # CSRF, decorators, safe redirects
├── data/
│   ├── .gitkeep
│   ├── traffic_rl.db               # Auto-generated SQLite DB
│   └── models/                     # Trained Q-table .npz artifacts
├── frontend/
│   ├── templates/
│   │   ├── base.html / auth_base.html
│   │   ├── auth/                   # login, signup, forgot_password, reset_password
│   │   ├── components/             # _sidebar, _topbar, _modal, _macros
│   │   ├── pages/                  # overview, simulation, rl_training, analytics,
│   │   │                           # comparison, reports, intersections, database, settings, architecture
│   │   └── errors/                 # 403, 404, 500
│   └── static/
│       ├── css/                    # design-system, layout, components, pages, auth, simulation
│       ├── js/                     # api, charts, app, auth, overview, intersections, database,
│       │                           # settings, simulation_renderer, simulation, rl_training, analytics, comparison
│       └── img/logo.svg
└── tests/
    ├── test_phase1.py              # Foundation, DB, CRUD & error handlers
    ├── test_phase2_auth.py         # Auth, scrypt, CSRF & password reset
    ├── test_phase3_simulation.py   # Physics, signal safety & sim APIs
    ├── test_phase4_rl.py           # Bellman math, persistence & live AI control
    └── test_phase5_analytics.py    # All routes, live Start/Stop, comparison & CSV
```

---

## Clean Setup & Run Instructions

### 1. Create Virtual Environment & Install Dependencies

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Install dependencies:
pip install -r requirements.txt
```

### 2. Database Initialization

No manual SQL script is required. On first startup, Flask automatically creates `data/traffic_rl.db`, applies all **12 tables (schema v3)**, enables `WAL` mode and foreign keys, and idempotently seeds the baseline intersection (`INT-MAIN-01`) and default RL hyperparameters.

### 3. Start the Application

```bash
python app.py
```

### 4. Open in Google Chrome

Navigate to: **http://127.0.0.1:5000**

*(Unauthenticated visits automatically redirect to `http://127.0.0.1:5000/login?next=/`.)*

### 5. Demo Login Instructions (No Hardcoded Production Password)

No default admin password is hardcoded into the codebase for security. To access the dashboard:
1. Click **Create an account** on the login page (or open `http://127.0.0.1:5000/signup`).
2. Register your evaluator/demo account (e.g., `demo@example.com` with any strong password: 8+ characters, uppercase, lowercase, and a number).
3. Sign in at `/login` with those credentials.
4. *(Optional)* Test **Forgot password?** to demonstrate the single-use SHA-256 reset token flow (local dev mode discloses honestly that SMTP is not configured).

### 6. Model Training Instructions

1. Open **AI Training** in the sidebar (`/rl-training`).
2. Select a scenario (recommended for strong RL vs Fixed-Time contrast: **Asymmetric Rush Hour (Heavy N/S)**), `120` episodes, `α = 0.15`, `γ = 0.90`, `seed = 42`.
3. Click **Start Training** and watch live episode progress, current reward, cumulative reward, and `ε` decay in real time (you can also test **Stop Training** mid-run).
4. Once complete, the trained Q-table is saved automatically to `data/models/*.npz` and registered in SQLite `q_tables`.

### 7. Run Automated Tests

```bash
python -m unittest discover -s tests -v
```

---

## Evaluator Demonstration Flow (Recommended 5 Minutes)

1. **Authentication:** Open `/` → show automatic redirect to `/login` → register or sign in → show topbar user badge & CSRF-protected logout.
2. **Traffic Simulation (Fixed-Time):** Open **Live Traffic Simulation**, click **Start**, switch density to *Rush Hour*, toggle speed (`2×`), point out cars/buses/trucks/motorcycles stopping cleanly at red with glowing brake lights and zero collisions. Click **Save Snapshot**.
3. **Genuine Q-Learning Training:** Open **AI Training**, click **Start Training** (`120` episodes), point out live progress bar, Bellman update proof card (`Q before → after`), and top visited states in the **Learned Q-Table Inspector**.
4. **Live AI Control:** Return to **Live Traffic Simulation**, change **Signal Controller Mode** to **Trained Q-Learning Agent**, click **Start**, and show the **Live Q-Learning Decision** inspector making real greedy actions while obeying yellow/all-red clearance.
5. **Fair Comparison & Analytics:** Open **Performance Comparison**, click **Run Benchmark** (`10` unseen seeds, `360s`, Fixed-Time `20s` green vs. Q-Learning), review wait/queue/throughput % improvements. Then open **Traffic Analytics** (6 real Chart.js charts).
6. **Reports & Database Verification:** Open **Reports** → click **Export CSV Report** (and **Print Summary**). Optionally open **Database & Logs** → click **Run Integrity Check** (`PRAGMA integrity_check: ok`, `0` FK violations).
