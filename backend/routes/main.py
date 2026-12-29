"""Web page routes rendering the smart-city Jinja2 interface."""

from __future__ import annotations

from flask import Blueprint, render_template

from backend.database.db import get_schema_inspection
from backend.models.comparison import list_comparison_runs
from backend.models.intersection import get_active_intersection, list_intersections
from backend.models.settings import get_settings_grouped
from backend.models.simulation import list_recent_simulation_runs
from backend.models.system_log import list_logs
from backend.services.analytics_service import get_analytics_payload, get_reports_context
from backend.services.rl_service import get_rl_status
from ai.environment.rl_env import RL_SCENARIOS
from backend.services.simulation_service import get_simulation_state
from backend.services.system_service import (
    get_overview_context,
    get_registered_routes,
    get_runtime_info,
)
from backend.utils.constants import PHASE_ROADMAP, RL_SPECIFICATION
from backend.utils.security import login_required
from ai.environment.traffic_simulation import DENSITY_PRESETS
from flask import g

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
@login_required
def overview():
    """System Hub dashboard displaying live readiness and operational telemetry."""
    context = get_overview_context(user_id=int(g.current_user["id"]))
    return render_template("pages/overview.html", active_page="overview", **context)


@main_bp.route("/analytics")
@login_required
def analytics():
    """Interactive Chart.js Traffic & AI Analytics dashboard."""
    data = get_analytics_payload(int(g.current_user["id"]))
    return render_template("pages/analytics.html", active_page="analytics", analytics_data=data)


@main_bp.route("/comparison")
@login_required
def comparison():
    """Fair side-by-side Fixed-Time vs. RL Adaptive Signal Performance Comparison."""
    history = list_comparison_runs(limit=12)
    rl_status = get_rl_status()
    return render_template(
        "pages/comparison.html",
        active_page="comparison",
        history=history,
        scenarios=RL_SCENARIOS,
        has_trained_model=rl_status["has_trained_model"],
        active_model=rl_status["active_model"],
    )


@main_bp.route("/reports")
@login_required
def reports():
    """Summary reports for simulation, AI training, comparison & CSV export."""
    context = get_reports_context(int(g.current_user["id"]))
    return render_template("pages/reports.html", active_page="reports", **context)


@main_bp.route("/simulation")
@login_required
def simulation():
    """Live 4-way traffic intersection simulation (Fixed-Time or trained Q-Learning)."""
    user_id = int(g.current_user["id"])
    state = get_simulation_state(user_id)
    active_intersection = get_active_intersection()
    recent_runs = list_recent_simulation_runs(limit=6)
    rl_status = get_rl_status()
    return render_template(
        "pages/simulation.html",
        active_page="simulation",
        initial_state=state,
        active_intersection=active_intersection,
        density_presets=DENSITY_PRESETS,
        recent_runs=recent_runs,
        has_trained_model=rl_status["has_trained_model"],
        active_model=rl_status["active_model"],
    )


@main_bp.route("/rl-training")
@login_required
def rl_training():
    """Genuine Tabular Q-Learning training, evaluation & Q-table inspection console."""
    status = get_rl_status()
    return render_template(
        "pages/rl_training.html",
        active_page="rl_training",
        rl_status=status,
    )


@main_bp.route("/intersections")
@login_required
def intersections():
    """Intersection topology & signal timing configuration manager."""
    items = list_intersections()
    return render_template(
        "pages/intersections.html",
        active_page="intersections",
        intersections=items,
    )


@main_bp.route("/database")
@login_required
def database():
    """Live SQLite schema inspector, storage metrics, and audit log viewer."""
    schema = get_schema_inspection()
    logs = list_logs(limit=40)
    return render_template(
        "pages/database.html",
        active_page="database",
        schema=schema,
        logs=logs,
    )


@main_bp.route("/settings")
@login_required
def settings():
    """Q-Learning hyperparameter, simulation, and reward weight configuration."""
    grouped = get_settings_grouped()
    return render_template(
        "pages/settings.html",
        active_page="settings",
        settings_grouped=grouped,
    )


@main_bp.route("/architecture")
@login_required
def architecture():
    """Modular architecture reference, RL mathematical spec, API registry, and roadmap."""
    routes = get_registered_routes()
    runtime = get_runtime_info()
    return render_template(
        "pages/architecture.html",
        active_page="architecture",
        routes=routes,
        runtime=runtime,
        roadmap=PHASE_ROADMAP,
        rl_spec=RL_SPECIFICATION,
    )
