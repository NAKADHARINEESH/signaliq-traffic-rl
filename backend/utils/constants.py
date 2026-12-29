"""Application-wide constants, default settings, and 6-phase roadmap definitions."""

from __future__ import annotations

APP_METADATA = {
    "name": "SignalIQ",
    "subtitle": "Adaptive Traffic Control",
    "title": "Reinforcement Learning-Based Adaptive Traffic Signal Optimization",
    "version": "6.0.0-final",
    "phase": 6,
    "total_phases": 6,
    "algorithm": "Tabular Q-Learning",
    "database_engine": "SQLite 3",
}

DEFAULT_INTERSECTION = {
    "code": "INT-MAIN-01",
    "name": "Central Avenue & Harbor Boulevard",
    "intersection_type": "four_way",
    "description": (
        "Reference 4-way signalized urban intersection configured for Phase 2 "
        "discrete-time traffic simulation and Phase 3 Q-Learning control."
    ),
    "lanes_north": 2,
    "lanes_south": 2,
    "lanes_east": 2,
    "lanes_west": 2,
    "approach_length_m": 250,
    "saturation_flow_veh_per_min": 18,
    "min_green_sec": 10,
    "max_green_sec": 60,
    "yellow_sec": 3,
    "all_red_sec": 2,
    "is_active": 1,
}

# Settings schema metadata: key -> (value, value_type, category, label, description, min_val, max_val)
DEFAULT_SETTINGS = [
    {
        "key": "rl_alpha",
        "value": "0.10",
        "value_type": "float",
        "category": "rl_hyperparameters",
        "label": "Learning Rate (alpha)",
        "description": "Step size controlling how rapidly new Q-value estimates override previous values.",
        "min_val": 0.01,
        "max_val": 1.0,
    },
    {
        "key": "rl_gamma",
        "value": "0.95",
        "value_type": "float",
        "category": "rl_hyperparameters",
        "label": "Discount Factor (gamma)",
        "description": "Weight assigned to expected future rewards versus immediate intersection delay reduction.",
        "min_val": 0.0,
        "max_val": 0.99,
    },
    {
        "key": "rl_epsilon_start",
        "value": "1.00",
        "value_type": "float",
        "category": "rl_hyperparameters",
        "label": "Initial Exploration (epsilon_0)",
        "description": "Starting probability of selecting an exploratory signal action during training.",
        "min_val": 0.0,
        "max_val": 1.0,
    },
    {
        "key": "rl_epsilon_end",
        "value": "0.05",
        "value_type": "float",
        "category": "rl_hyperparameters",
        "label": "Minimum Exploration (epsilon_min)",
        "description": "Lower bound on exploration probability to retain minimal policy adaptability.",
        "min_val": 0.0,
        "max_val": 0.5,
    },
    {
        "key": "rl_epsilon_decay",
        "value": "0.995",
        "value_type": "float",
        "category": "rl_hyperparameters",
        "label": "Exploration Decay Rate",
        "description": "Multiplicative decay factor applied to epsilon after each completed training episode.",
        "min_val": 0.8,
        "max_val": 0.9999,
    },
    {
        "key": "rl_default_episodes",
        "value": "200",
        "value_type": "int",
        "category": "rl_hyperparameters",
        "label": "Default Training Episodes",
        "description": "Standard number of episodes queued when running a new Q-Learning training session.",
        "min_val": 10,
        "max_val": 5000,
    },
    {
        "key": "sim_step_duration_sec",
        "value": "5",
        "value_type": "int",
        "category": "simulation",
        "label": "Decision Step Interval (sec)",
        "description": "Discrete simulation seconds elapsed between consecutive RL agent state observations.",
        "min_val": 1,
        "max_val": 30,
    },
    {
        "key": "sim_episode_steps",
        "value": "120",
        "value_type": "int",
        "category": "simulation",
        "label": "Steps per Episode",
        "description": "Total decision steps per simulated episode (e.g., 120 x 5s = 600s / 10 minutes).",
        "min_val": 20,
        "max_val": 1440,
    },
    {
        "key": "sim_queue_bin_size",
        "value": "5",
        "value_type": "int",
        "category": "simulation",
        "label": "Queue Discretization Bin Size",
        "description": "Number of queued vehicles grouped into one discrete state bucket for tabular Q-Learning.",
        "min_val": 1,
        "max_val": 20,
    },
    {
        "key": "sim_max_queue_per_approach",
        "value": "40",
        "value_type": "int",
        "category": "simulation",
        "label": "Max Queue Capacity (vehicles)",
        "description": "Physical vehicle queue cap per approach before spillback penalty applies.",
        "min_val": 10,
        "max_val": 200,
    },
    {
        "key": "reward_wait_penalty",
        "value": "1.0",
        "value_type": "float",
        "category": "reward_function",
        "label": "Queue Wait Penalty Weight",
        "description": "Negative reward multiplier applied per queued vehicle waiting at a red signal.",
        "min_val": 0.1,
        "max_val": 10.0,
    },
    {
        "key": "reward_switch_penalty",
        "value": "2.0",
        "value_type": "float",
        "category": "reward_function",
        "label": "Phase Switch Penalty Weight",
        "description": "Penalty applied when switching active green phases to discourage signal thrashing.",
        "min_val": 0.0,
        "max_val": 20.0,
    },
]

PHASE_ROADMAP = [
    {
        "phase": 1,
        "title": "Project Foundation & Architecture",
        "short_title": "Foundation",
        "status": "completed",
        "summary": (
            "Modular Flask factory, SQLite schema for all six phases, intersection "
            "and hyperparameter persistence, AI interfaces, and responsive dark smart-city UI."
        ),
        "deliverables": [
            "Clean backend / frontend / AI / data architecture",
            "Normalized 9-table SQLite schema & integrity verification",
            "Intersection topology & RL hyperparameter management",
            "Premium dark smart-city design system & reusable components",
        ],
    },
    {
        "phase": 2,
        "title": "Login, Signup & Authentication",
        "short_title": "Authentication",
        "status": "completed",
        "summary": (
            "Secure Flask session authentication with scrypt password hashing, CSRF protection, "
            "protected dashboard routes, and a local single-use password reset flow."
        ),
        "deliverables": [
            "Dark smart-city login, signup & forgot-password UI",
            "Werkzeug scrypt hashing & parameterized SQLite users table",
            "Session hardening, CSRF guard & route protection",
            "Local single-use SHA-256 hashed reset token flow",
        ],
    },
    {
        "phase": 3,
        "title": "Traffic Intersection Simulation",
        "short_title": "Simulation",
        "status": "completed",
        "summary": (
            "Working 4-way top-down traffic intersection simulator using a decoupled "
            "Python/NumPy physics engine and smooth HTML5 Canvas rendering (Fixed-Time baseline)."
        ),
        "deliverables": [
            "North, South, East, West right-hand lane geometry",
            "Cars, Buses, Trucks, and Motorcycles with braking physics",
            "Collision-free car-following & safe red/yellow/green transitions",
            "Start, Pause, Resume, Reset, speed, density & SQLite snapshot controls",
        ],
    },
    {
        "phase": 4,
        "title": "Q-Learning Agent & Training Pipeline",
        "short_title": "Q-Learning RL",
        "status": "completed",
        "summary": (
            "Genuine NumPy tabular Q-Learning agent with epsilon-greedy exploration, "
            "Bellman value updates, .npz persistence, and live simulation AI control."
        ),
        "deliverables": [
            "Discretized (N,S,E,W,phase) state space & safe 6-action space",
            "Multi-objective reward (throughput, wait, queue, switch penalty)",
            "Real training episodes, Q-table inspector & unseen-seed evaluation",
            "Live Q-Learning controller option inside 4-way Canvas simulation",
        ],
    },
    {
        "phase": 5,
        "title": "Dashboard, Analytics & Comparison",
        "short_title": "Analytics & Reports",
        "status": "completed",
        "summary": (
            "Premium smart-city dashboard connecting live simulation, progressive AI training, "
            "6 Chart.js analytics charts, fair Fixed-Time vs. RL comparison, and CSV reports."
        ),
        "deliverables": [
            "Complete sidebar & real-time operational overview KPIs",
            "6 interactive Chart.js analytics panels with zero fake data",
            "Fair paired-seed comparison runner persisted in SQLite",
            "Summary reports page with RFC-4180 CSV export & print support",
        ],
    },
    {
        "phase": 6,
        "title": "Testing, Bug Fixing & Final Delivery",
        "short_title": "Final Delivery",
        "status": "completed",
        "summary": (
            "Full end-to-end verification across all 20 checklist items, code/UI fixes, "
            "academic project report, clean-setup guide, and evaluator demo checklist."
        ),
        "deliverables": [
            "Automated test suite covering Phases 1–6 (29/29 passing)",
            "Security, CSRF, static assets & DOM ID audit",
            "Complete 16-section academic PROJECT_REPORT.md",
            "Final README.md, requirements.txt & clean-start verification",
        ],
    },
]

# Reference specification for Phase 2/3 formulation (displayed on Architecture page)
RL_SPECIFICATION = {
    "state_space": {
        "name": "Discrete Traffic State Vector",
        "formula": "s = (q_N, q_S, q_E, q_W, p, t_e)",
        "description": (
            "Each approach queue length is binned by queue_bin_size into discrete congestion levels "
            "(e.g., 0=Clear, 1=Light, 2=Moderate, 3=Heavy, 4=Saturated), combined with the active "
            "signal phase p ∈ {NS_GREEN, EW_GREEN} and elapsed green bucket t_e."
        ),
    },
    "action_space": {
        "name": "Binary Signal Phase Control",
        "formula": "a ∈ {0: HOLD_PHASE, 1: SWITCH_PHASE}",
        "description": (
            "HOLD maintains the current green signal (up to max_green_sec). "
            "SWITCH triggers mandatory yellow and all-red clearance intervals before serving the "
            "opposing approach, permitted only after min_green_sec has elapsed."
        ),
    },
    "reward_function": {
        "name": "Delay & Thrashing Penalty Reward",
        "formula": "r_t = -w_wait · Σ q_i(t) - w_switch · 𝟙[phase changed]",
        "description": (
            "Maximizing cumulative discounted reward minimizes total queued vehicle-seconds across "
            "all four approaches while penalizing unnecessary rapid phase switches."
        ),
    },
    "bellman_update": {
        "name": "Tabular Q-Learning Update Rule",
        "formula": "Q(s, a) ← Q(s, a) + α [ r + γ · max_a' Q(s', a') - Q(s, a) ]",
        "description": (
            "Off-policy temporal-difference update executed at each discrete decision step "
            "with epsilon-greedy action selection decaying across training episodes."
        ),
    },
}
