"""System runtime telemetry, API discovery, and architecture metadata services."""

from __future__ import annotations

from importlib.metadata import version as pkg_version
import platform
import sys
from typing import Any

import numpy as np
from flask import current_app

from backend.database.db import get_schema_inspection
from backend.models.comparison import count_comparison_runs, get_latest_comparison
from backend.models.intersection import get_active_intersection, list_intersections
from backend.models.settings import get_settings_map
from backend.models.simulation import get_ai_pipeline_counts
from backend.models.training import get_active_q_table_record
from backend.services.simulation_service import get_simulation_state
from backend.utils.constants import APP_METADATA, PHASE_ROADMAP, RL_SPECIFICATION


def get_runtime_info() -> dict[str, Any]:
    """Return real runtime environment versions."""
    return {
        "python_version": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "flask_version": pkg_version("flask"),
        "numpy_version": np.__version__,
        "os_platform": f"{platform.system()} {platform.release()}",
        "environment": current_app.config.get("ENV_NAME", "development"),
        "debug_mode": bool(current_app.debug),
        "executable": sys.executable,
    }


def get_health_payload() -> dict[str, Any]:
    """Build real system health snapshot for /api/health and live UI badge."""
    schema = get_schema_inspection()
    counts = get_ai_pipeline_counts()
    return {
        "status": "healthy",
        "app": APP_METADATA,
        "runtime": {
            "python": platform.python_version(),
            "flask": pkg_version("flask"),
            "numpy": np.__version__,
            "environment": current_app.config.get("ENV_NAME", "development"),
        },
        "database": {
            "connected": True,
            "file": schema["database_file"],
            "sqlite_version": schema["sqlite_version"],
            "schema_version": schema["schema_version"],
            "table_count": schema["table_count"],
            "total_rows": schema["total_rows"],
            "file_size_kb": schema["file_size_kb"],
        },
        "pipeline_counts": counts,
    }


def get_registered_routes() -> list[dict[str, Any]]:
    """Inspect live Flask url_map for Architecture page API registry."""
    routes = []
    for rule in sorted(current_app.url_map.iter_rules(), key=lambda r: r.rule):
        if rule.endpoint == "static":
            continue
        methods = sorted(m for m in rule.methods if m not in ("HEAD", "OPTIONS"))
        is_api = rule.rule.startswith("/api/")
        routes.append(
            {
                "rule": rule.rule,
                "methods": methods,
                "endpoint": rule.endpoint,
                "kind": "REST API" if is_api else "Web Page",
            }
        )
    return routes


def get_overview_context(user_id: int | None = None) -> dict[str, Any]:
    """Aggregate real operational, simulation, RL & SQLite metrics for Dashboard Overview."""
    schema = get_schema_inspection()
    active_intersection = get_active_intersection()
    all_intersections = list_intersections()
    settings = get_settings_map()
    pipeline_counts = get_ai_pipeline_counts()
    runtime = get_runtime_info()
    active_model = get_active_q_table_record()
    latest_cmp = get_latest_comparison()

    sim_state = get_simulation_state(user_id) if user_id is not None else None
    sim_metrics = sim_state["metrics"] if sim_state else {}
    sim_time = sim_state["sim_time_sec"] if sim_state else 0.0
    sim_throughput = (
        round((sim_metrics.get("total_cleared", 0) / sim_time) * 60.0, 1)
        if sim_time > 0
        else 0.0
    )

    completed_phases = sum(1 for p in PHASE_ROADMAP if p["status"] == "completed")

    return {
        "schema": schema,
        "active_intersection": active_intersection,
        "intersection_count": len(all_intersections),
        "settings": settings,
        "pipeline_counts": pipeline_counts,
        "comparison_count": count_comparison_runs(),
        "active_model": active_model,
        "latest_comparison": latest_cmp,
        "live_sim": sim_state,
        "live_throughput": sim_throughput,
        "runtime": runtime,
        "roadmap": PHASE_ROADMAP,
        "completed_phases": completed_phases,
        "total_phases": len(PHASE_ROADMAP),
        "rl_spec": RL_SPECIFICATION,
    }
