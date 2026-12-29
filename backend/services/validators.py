"""Input validation utilities for intersections and RL configuration settings."""

from __future__ import annotations

import re
from typing import Any

CODE_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9\-_]{2,24}$")


def validate_intersection_payload(
    raw: dict[str, Any],
) -> tuple[dict[str, Any] | None, dict[str, str]]:
    """Validate and coerce an intersection create/update JSON payload."""
    errors: dict[str, str] = {}

    code = str(raw.get("code", "")).strip().upper()
    if not CODE_PATTERN.match(code):
        errors["code"] = (
            "Code must be 3-25 uppercase letters, digits, hyphens, or underscores."
        )

    name = str(raw.get("name", "")).strip()
    if len(name) < 3 or len(name) > 100:
        errors["name"] = "Intersection name must be between 3 and 100 characters."

    intersection_type = str(raw.get("intersection_type", "four_way")).strip()
    if intersection_type not in ("four_way", "t_junction"):
        errors["intersection_type"] = "Type must be 'four_way' or 't_junction'."

    description = str(raw.get("description", "")).strip()[:400]

    def _parse_int(field: str, min_v: int, max_v: int, label: str) -> int:
        val = raw.get(field)
        try:
            parsed = int(val)
        except (TypeError, ValueError):
            errors[field] = f"{label} must be an integer."
            return min_v
        if not (min_v <= parsed <= max_v):
            errors[field] = f"{label} must be between {min_v} and {max_v}."
        return parsed

    lanes_north = _parse_int("lanes_north", 1, 6, "North lanes")
    lanes_south = _parse_int("lanes_south", 1, 6, "South lanes")
    lanes_east = _parse_int("lanes_east", 1, 6, "East lanes")
    lanes_west = _parse_int("lanes_west", 1, 6, "West lanes")
    approach_length_m = _parse_int("approach_length_m", 50, 1000, "Approach length (m)")
    saturation_flow = _parse_int(
        "saturation_flow_veh_per_min", 4, 60, "Saturation flow (veh/min)"
    )
    min_green_sec = _parse_int("min_green_sec", 5, 60, "Minimum green time (sec)")
    max_green_sec = _parse_int("max_green_sec", 15, 180, "Maximum green time (sec)")
    yellow_sec = _parse_int("yellow_sec", 2, 10, "Yellow clearance (sec)")
    all_red_sec = _parse_int("all_red_sec", 0, 10, "All-red clearance (sec)")

    if "min_green_sec" not in errors and "max_green_sec" not in errors:
        if max_green_sec <= min_green_sec:
            errors["max_green_sec"] = (
                "Maximum green time must be strictly greater than minimum green time."
            )

    if errors:
        return None, errors

    return {
        "code": code,
        "name": name,
        "intersection_type": intersection_type,
        "description": description,
        "lanes_north": lanes_north,
        "lanes_south": lanes_south,
        "lanes_east": lanes_east,
        "lanes_west": lanes_west,
        "approach_length_m": approach_length_m,
        "saturation_flow_veh_per_min": saturation_flow,
        "min_green_sec": min_green_sec,
        "max_green_sec": max_green_sec,
        "yellow_sec": yellow_sec,
        "all_red_sec": all_red_sec,
        "is_active": bool(raw.get("is_active", False)),
    }, {}


def validate_settings_payload(
    raw: dict[str, Any],
    existing_settings: list[dict[str, Any]],
) -> tuple[dict[str, str] | None, dict[str, str]]:
    """Validate partial or complete settings updates against schema bounds."""
    schema_by_key = {s["key"]: s for s in existing_settings}
    errors: dict[str, str] = {}
    cleaned: dict[str, str] = {}
    effective_values: dict[str, float] = {}

    for key, spec in schema_by_key.items():
        if key in raw:
            val = raw[key]
            try:
                if spec["value_type"] == "int":
                    num = int(float(val))
                    if float(val) != float(num):
                        errors[key] = f"{spec['label']} must be a whole number."
                        continue
                    numeric_val = float(num)
                    formatted = str(num)
                elif spec["value_type"] == "float":
                    numeric_val = float(val)
                    formatted = f"{numeric_val:.4f}".rstrip("0").rstrip(".")
                    if "." not in formatted and spec["key"] in ("rl_alpha", "rl_gamma", "rl_epsilon_start", "rl_epsilon_end"):
                        formatted = f"{numeric_val:.2f}"
                else:
                    cleaned[key] = str(val).strip()
                    continue
            except (TypeError, ValueError):
                errors[key] = f"{spec['label']} must be a valid number."
                continue

            min_v = spec.get("min_val")
            max_v = spec.get("max_val")
            if min_v is not None and numeric_val < min_v:
                errors[key] = f"{spec['label']} must be at least {min_v}."
                continue
            if max_v is not None and numeric_val > max_v:
                errors[key] = f"{spec['label']} must be at most {max_v}."
                continue

            cleaned[key] = formatted
            effective_values[key] = numeric_val
        else:
            if spec["value_type"] in ("int", "float"):
                effective_values[key] = float(spec["value"])

    if not cleaned and not errors:
        errors["_form"] = "No recognized settings were provided."

    # Cross-field RL invariant: epsilon_end <= epsilon_start
    if (
        "rl_epsilon_start" in effective_values
        and "rl_epsilon_end" in effective_values
        and effective_values["rl_epsilon_end"] > effective_values["rl_epsilon_start"]
    ):
        errors["rl_epsilon_end"] = (
            "Minimum exploration (epsilon_min) cannot exceed initial exploration (epsilon_0)."
        )

    if errors:
        return None, errors

    return cleaned, {}
