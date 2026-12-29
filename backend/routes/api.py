"""REST API endpoints for health, intersections, settings, database, and logs."""

from __future__ import annotations

import sqlite3

from flask import Blueprint, Response, g, request

from backend.database.db import get_schema_inspection, run_integrity_check
from backend.models.comparison import list_comparison_runs
from backend.models.intersection import (
    create_intersection,
    delete_intersection,
    get_active_intersection,
    get_intersection_by_id,
    list_intersections,
    set_active_intersection,
    update_intersection,
)
from backend.models.settings import list_settings, update_settings
from backend.models.simulation import list_recent_simulation_runs, save_simulation_run
from backend.models.system_log import list_logs, record_log
from backend.services.analytics_service import (
    build_csv_report,
    get_analytics_payload,
    run_and_save_comparison,
)
from backend.services.rl_service import (
    evaluate_active_model,
    get_rl_status,
    load_active_agent,
    reset_trained_models,
    run_training_session,
    start_live_training,
    step_live_training,
    stop_live_training,
)
from backend.services.simulation_service import (
    configure_simulation,
    get_simulation_state,
    get_user_simulation,
    pause_simulation,
    reset_simulation,
    start_simulation,
    step_simulation,
)
from backend.services.system_service import get_health_payload
from backend.services.validators import (
    validate_intersection_payload,
    validate_settings_payload,
)
from backend.utils.constants import PHASE_ROADMAP
from backend.utils.responses import api_error, api_success
from backend.utils.security import api_login_required

api_bp = Blueprint("api", __name__)


@api_bp.route("/health", methods=["GET"])
def health():
    """Return live application, runtime, and SQLite health status."""
    return api_success(data=get_health_payload())


@api_bp.route("/phases", methods=["GET"])
def phases():
    """Return structured 6-phase development roadmap."""
    return api_success(data=PHASE_ROADMAP)


# ---------------------------------------------------------------------------
# Intersections CRUD
# ---------------------------------------------------------------------------


@api_bp.route("/intersections", methods=["GET"])
@api_login_required
def api_list_intersections():
    items = list_intersections()
    return api_success(data=items, meta={"count": len(items)})


@api_bp.route("/intersections/<int:intersection_id>", methods=["GET"])
@api_login_required
def api_get_intersection(intersection_id: int):
    item = get_intersection_by_id(intersection_id)
    if item is None:
        return api_error("Intersection not found.", status_code=404)
    return api_success(data=item)


@api_bp.route("/intersections", methods=["POST"])
@api_login_required
def api_create_intersection():
    raw = request.get_json(silent=True) or {}
    cleaned, errors = validate_intersection_payload(raw)
    if errors:
        return api_error("Validation failed.", status_code=400, errors=errors)

    assert cleaned is not None
    try:
        created = create_intersection(cleaned)
    except sqlite3.IntegrityError:
        return api_error(
            f"An intersection with code '{cleaned['code']}' already exists.",
            status_code=409,
            errors={"code": "Code must be unique."},
        )

    record_log(
        "INFO",
        "intersections",
        "Intersection created",
        f"Created {created['code']} ({created['name']}).",
    )
    return api_success(
        data=created,
        message=f"Intersection '{created['code']}' created successfully.",
        status_code=201,
    )


@api_bp.route("/intersections/<int:intersection_id>", methods=["PUT"])
@api_login_required
def api_update_intersection(intersection_id: int):
    raw = request.get_json(silent=True) or {}
    cleaned, errors = validate_intersection_payload(raw)
    if errors:
        return api_error("Validation failed.", status_code=400, errors=errors)

    assert cleaned is not None
    try:
        updated = update_intersection(intersection_id, cleaned)
    except sqlite3.IntegrityError:
        return api_error(
            f"An intersection with code '{cleaned['code']}' already exists.",
            status_code=409,
            errors={"code": "Code must be unique."},
        )

    if updated is None:
        return api_error("Intersection not found.", status_code=404)

    record_log(
        "INFO",
        "intersections",
        "Intersection updated",
        f"Updated {updated['code']} ({updated['name']}).",
    )
    return api_success(
        data=updated,
        message=f"Intersection '{updated['code']}' updated successfully.",
    )


@api_bp.route("/intersections/<int:intersection_id>/activate", methods=["POST"])
@api_login_required
def api_activate_intersection(intersection_id: int):
    activated = set_active_intersection(intersection_id)
    if activated is None:
        return api_error("Intersection not found.", status_code=404)

    record_log(
        "INFO",
        "intersections",
        "Active intersection changed",
        f"Set {activated['code']} as active simulation intersection.",
    )
    return api_success(
        data=activated,
        message=f"'{activated['code']}' is now the active intersection.",
    )


@api_bp.route("/intersections/<int:intersection_id>", methods=["DELETE"])
@api_login_required
def api_delete_intersection(intersection_id: int):
    existing = get_intersection_by_id(intersection_id)
    deleted, reason = delete_intersection(intersection_id)
    if not deleted:
        status = 404 if reason == "Intersection not found." else 409
        return api_error(reason or "Unable to delete intersection.", status_code=status)

    if existing:
        record_log(
            "WARNING",
            "intersections",
            "Intersection deleted",
            f"Removed {existing['code']} ({existing['name']}).",
        )
    return api_success(message="Intersection deleted successfully.")


# ---------------------------------------------------------------------------
# System & RL Hyperparameter Settings
# ---------------------------------------------------------------------------


@api_bp.route("/settings", methods=["GET"])
@api_login_required
def api_get_settings():
    items = list_settings()
    return api_success(data=items, meta={"count": len(items)})


@api_bp.route("/settings", methods=["PUT"])
@api_login_required
def api_update_settings():
    raw = request.get_json(silent=True) or {}
    existing = list_settings()
    cleaned, errors = validate_settings_payload(raw, existing)
    if errors:
        return api_error("Invalid settings provided.", status_code=400, errors=errors)

    assert cleaned is not None
    updated = update_settings(cleaned)
    changed_keys = ", ".join(sorted(cleaned.keys()))
    record_log(
        "INFO",
        "settings",
        "Settings updated",
        f"Updated {len(cleaned)} parameter(s): {changed_keys}.",
    )
    return api_success(
        data=updated,
        message=f"Saved {len(cleaned)} configuration setting(s).",
    )


# ---------------------------------------------------------------------------
# Database Inspector & Audit Logs
# ---------------------------------------------------------------------------


@api_bp.route("/database/status", methods=["GET"])
@api_login_required
def api_database_status():
    return api_success(data=get_schema_inspection())


@api_bp.route("/database/integrity-check", methods=["POST"])
@api_login_required
def api_database_integrity_check():
    result = run_integrity_check()
    level = "INFO" if result["healthy"] else "ERROR"
    record_log(
        level,
        "database.check",
        "Integrity check executed",
        f"Result healthy={result['healthy']}, fk_violations={result['foreign_key_violations']}.",
    )
    return api_success(
        data=result,
        message="Database integrity verified: OK."
        if result["healthy"]
        else "Database integrity issues detected.",
    )


@api_bp.route("/system/logs", methods=["GET"])
@api_login_required
def api_system_logs():
    level = request.args.get("level")
    limit_raw = request.args.get("limit", "50")
    try:
        limit = int(limit_raw)
    except ValueError:
        limit = 50
    logs = list_logs(limit=limit, level=level)
    return api_success(data=logs, meta={"count": len(logs)})


# ---------------------------------------------------------------------------
# Phase 3: Four-Way Traffic Intersection Simulation (Fixed-Time Baseline)
# ---------------------------------------------------------------------------


@api_bp.route("/simulation/state", methods=["GET"])
@api_login_required
def api_simulation_state():
    return api_success(data=get_simulation_state(int(g.current_user["id"])))


@api_bp.route("/simulation/start", methods=["POST"])
@api_login_required
def api_simulation_start():
    payload = request.get_json(silent=True) or {}
    state = start_simulation(int(g.current_user["id"]), options=payload)
    return api_success(data=state, message="Simulation running (Fixed-Time baseline).")


@api_bp.route("/simulation/pause", methods=["POST"])
@api_login_required
def api_simulation_pause():
    state = pause_simulation(int(g.current_user["id"]))
    return api_success(data=state, message="Simulation paused.")


@api_bp.route("/simulation/step", methods=["POST"])
@api_login_required
def api_simulation_step():
    payload = request.get_json(silent=True) or {}
    try:
        substeps = int(payload.get("steps", 1))
    except (TypeError, ValueError):
        substeps = 1
    state = step_simulation(int(g.current_user["id"]), substeps=substeps)
    return api_success(data=state)


@api_bp.route("/simulation/config", methods=["POST"])
@api_login_required
def api_simulation_config():
    payload = request.get_json(silent=True) or {}
    state = configure_simulation(int(g.current_user["id"]), options=payload)
    return api_success(data=state, message="Simulation parameters updated.")


@api_bp.route("/simulation/reset", methods=["POST"])
@api_login_required
def api_simulation_reset():
    payload = request.get_json(silent=True) or {}
    state = reset_simulation(int(g.current_user["id"]), options=payload)
    return api_success(data=state, message="Simulation reset to t = 0.0s.")


@api_bp.route("/simulation/save", methods=["POST"])
@api_login_required
def api_simulation_save():
    payload = request.get_json(silent=True) or {}
    state = get_simulation_state(int(g.current_user["id"]))
    if state["step_count"] == 0:
        return api_error("Run the simulation before saving a snapshot.", status_code=400)
    active = get_active_intersection()
    if active is None:
        return api_error("No active intersection configured.", status_code=400)
    saved = save_simulation_run(
        intersection_id=int(active["id"]),
        state=state,
        name=payload.get("name"),
    )
    record_log(
        "INFO",
        "simulation",
        "Simulation snapshot saved",
        f"Saved Fixed-Time run '{saved['name']}' (steps={saved['total_steps']}, cleared={saved['vehicles_cleared']}).",
    )
    runs = list_recent_simulation_runs(limit=6)
    return api_success(
        data={"saved": saved, "recent_runs": runs},
        message=f"Snapshot '{saved['name']}' saved to SQLite.",
        status_code=201,
    )


@api_bp.route("/simulation/controller", methods=["POST"])
@api_login_required
def api_simulation_controller():
    """Switch live simulation between Fixed-Time and trained Q-Learning agent."""
    payload = request.get_json(silent=True) or {}
    mode = str(payload.get("mode", "fixed_time")).strip().lower()
    if mode not in ("fixed_time", "q_learning"):
        return api_error("Controller mode must be 'fixed_time' or 'q_learning'.", status_code=400)

    user_id = int(g.current_user["id"])
    sim = get_user_simulation(user_id)

    if mode == "q_learning":
        agent, record = load_active_agent()
        if agent is None or record is None:
            return api_error(
                "No trained Q-Learning model is available yet. Train an agent on the RL Training page first.",
                status_code=400,
            )
        state = sim.set_controller_mode("q_learning", agent=agent)
        record_log(
            "INFO",
            "simulation.controller",
            "AI controller enabled",
            f"Attached trained model '{record['label']}' ({record['state_count']} states) to live simulation.",
        )
        return api_success(
            data=state,
            message=f"Live AI Control enabled using '{record['label']}'.",
        )

    state = sim.set_controller_mode("fixed_time")
    return api_success(data=state, message="Switched live simulation to Fixed-Time baseline.")


# ---------------------------------------------------------------------------
# Phase 4: Genuine Tabular Q-Learning Training, Evaluation & Q-Table API
# ---------------------------------------------------------------------------


@api_bp.route("/rl/status", methods=["GET"])
@api_login_required
def api_rl_status():
    return api_success(data=get_rl_status())


@api_bp.route("/rl/train", methods=["POST"])
@api_login_required
def api_rl_train():
    payload = request.get_json(silent=True) or {}
    try:
        result = run_training_session(payload)
    except ValueError as exc:
        return api_error(str(exc), status_code=400)
    return api_success(
        data=result,
        message=f"Training complete: {len(result['episodes'])} episodes, {result['q_summary']['state_count']} Q-states learned.",
        status_code=201,
    )


@api_bp.route("/rl/evaluate", methods=["POST"])
@api_login_required
def api_rl_evaluate():
    payload = request.get_json(silent=True) or {}
    try:
        result = evaluate_active_model(payload)
    except ValueError as exc:
        return api_error(str(exc), status_code=400)
    return api_success(
        data=result,
        message="Evaluated trained Q-Learning policy against Fixed-Time baseline.",
    )


@api_bp.route("/rl/q-table", methods=["GET"])
@api_login_required
def api_rl_q_table():
    agent, record = load_active_agent()
    if agent is None or record is None:
        return api_success(data={"has_model": False, "q_summary": None})
    limit = 30
    try:
        limit = max(5, min(int(request.args.get("limit", "30")), 100))
    except ValueError:
        pass
    return api_success(
        data={
            "has_model": True,
            "model": record,
            "q_summary": agent.get_summary(top_n=limit),
        }
    )


@api_bp.route("/rl/reset", methods=["POST"])
@api_login_required
def api_rl_reset():
    # Detach AI agent from active user simulation if running
    user_id = int(g.current_user["id"])
    stop_live_training(user_id)
    sim = get_user_simulation(user_id)
    if sim.controller_mode == "q_learning":
        sim.set_controller_mode("fixed_time")
    removed = reset_trained_models()
    return api_success(
        data={"removed_files": removed},
        message="Reset complete. All saved Q-tables and training sessions were cleared for retraining.",
    )


@api_bp.route("/rl/train/start", methods=["POST"])
@api_login_required
def api_rl_train_start():
    payload = request.get_json(silent=True) or {}
    try:
        data = start_live_training(int(g.current_user["id"]), payload)
    except ValueError as exc:
        return api_error(str(exc), status_code=400)
    return api_success(data=data, message="Live Q-Learning training started.")


@api_bp.route("/rl/train/step", methods=["POST"])
@api_login_required
def api_rl_train_step():
    payload = request.get_json(silent=True) or {}
    try:
        batch_size = int(payload.get("batch_size", 6))
    except (TypeError, ValueError):
        batch_size = 6
    try:
        data = step_live_training(int(g.current_user["id"]), batch_size=batch_size)
    except ValueError as exc:
        return api_error(str(exc), status_code=400)
    return api_success(data=data)


@api_bp.route("/rl/train/stop", methods=["POST"])
@api_login_required
def api_rl_train_stop():
    data = stop_live_training(int(g.current_user["id"]))
    msg = (
        f"Training stopped after {data['completed']} episode(s). Progress saved."
        if data.get("stopped")
        else "No active training job to stop."
    )
    return api_success(data=data, message=msg)


# ---------------------------------------------------------------------------
# Phase 5: Analytics, Fair Performance Comparison & CSV Reports API
# ---------------------------------------------------------------------------


@api_bp.route("/analytics/data", methods=["GET"])
@api_login_required
def api_analytics_data():
    return api_success(data=get_analytics_payload(int(g.current_user["id"])))


@api_bp.route("/comparison/history", methods=["GET"])
@api_login_required
def api_comparison_history():
    rows = list_comparison_runs(limit=12)
    return api_success(data=rows, meta={"count": len(rows)})


@api_bp.route("/comparison/run", methods=["POST"])
@api_login_required
def api_comparison_run():
    payload = request.get_json(silent=True) or {}
    try:
        data = run_and_save_comparison(payload)
    except ValueError as exc:
        return api_error(str(exc), status_code=400)
    return api_success(
        data=data,
        message="Fair paired-seed comparison completed and saved to SQLite.",
        status_code=201,
    )


@api_bp.route("/reports/export.csv", methods=["GET"])
@api_login_required
def api_reports_export_csv():
    csv_text = build_csv_report(int(g.current_user["id"]))
    record_log("INFO", "reports", "CSV report exported", "Operator downloaded SignalIQ CSV report.")
    return Response(
        csv_text,
        mimetype="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="signaliq_traffic_rl_report.csv"',
            "Cache-Control": "no-store",
        },
    )
