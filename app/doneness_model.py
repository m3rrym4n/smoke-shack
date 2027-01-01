"""Predicted doneness curve for a cook.

This is an intentionally simple estimate ported from the interactive cook
model.  The heat-model defaults are kept together so they can be tuned later.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.doneness import rate_at

MODEL_CONSTANTS: dict[str, Any] = {
    "pre": 225.0,
    "post": 350.0,
    "hold": 150.0,
    "drop": 40.0,
    "kPre": 0.17,
    "kWrap": 0.09,
    "kHold": 0.25,
    "ev": 9.1,
    "m0": 45.0,
    "max_hours": 48.0,
    "table": "brisket",
    "fb": 175.0,
    "time_step_hours": 0.01,
    "stall_lookback_steps": 50,
    "stall_temp_f": 145.0,
}


def predict_curve(
    params: Mapping[str, Any], start_temp_f: float, target: float = 100.0
) -> dict[str, Any]:
    """Predict probe temperature and doneness over the course of a cook.

    The model has three phases: pre-wrap, wrapped, and hold.  It is a pure
    numerical estimate and does not read or write application state.
    """
    options = {**MODEL_CONSTANTS, **params}
    time_step_hours = float(options["time_step_hours"])
    stall_lookback_steps = int(options["stall_lookback_steps"])
    stall_temp_f = float(options["stall_temp_f"])
    t = 0.0
    probe_f = start_temp_f
    doneness = 0.0
    moisture = float(options["m0"])
    phase = "pre"
    setpoint_f = float(options["pre"])
    points: list[dict[str, float]] = []
    history: list[float] = []
    wrap: dict[str, Any] | None = None
    drop: dict[str, float] | None = None
    done: dict[str, float] | None = None
    milestones: dict[str, float] = {}
    next_milestone = 0
    milestone_values = (25.0, 50.0, 75.0, 100.0)
    step = 0

    while t < float(options["max_hours"]):
        if phase == "pre":
            heat_factor = float(options["kPre"])
        elif phase == "wrap":
            heat_factor = float(options["kWrap"])
        else:
            heat_factor = float(options["kHold"])

        evaporation = 0.0
        if phase != "hold":
            evaporation = float(options["ev"]) * 2 ** ((probe_f - 160) / 10)
            evaporation *= min(1.0, moisture / 10)
            if phase == "wrap":
                evaporation *= 0.1
            moisture = max(0.0, moisture - evaporation * time_step_hours)

        probe_f += (heat_factor * (setpoint_f - probe_f) - evaporation) * time_step_hours
        doneness += rate_at(probe_f, str(options["table"])) * time_step_hours
        t += time_step_hours

        history.append(probe_f)
        if step % 5 == 0:
            points.append(
                {
                    "t_hours": t,
                    "probe_f": probe_f,
                    "doneness": doneness,
                    "setpoint_f": setpoint_f,
                }
            )
        step += 1

        if phase == "pre" and probe_f >= stall_temp_f:
            lookback = len(history) - (stall_lookback_steps + 1)
            rising = probe_f - history[lookback] if lookback >= 0 else 99.0
            if rising < 1.5 or probe_f >= float(options["fb"]):
                phase = "wrap"
                setpoint_f = float(options["post"])
                wrap = {
                    "t_hours": t,
                    "probe_f": probe_f,
                    "stall": rising < 1.5,
                }

        if phase == "wrap" and doneness >= float(options["drop"]):
            phase = "hold"
            setpoint_f = float(options["hold"])
            drop = {"t_hours": t, "probe_f": probe_f, "doneness": doneness}

        while (
            next_milestone < len(milestone_values)
            and doneness >= milestone_values[next_milestone]
        ):
            value = milestone_values[next_milestone]
            milestones[str(int(value))] = t
            next_milestone += 1

        if doneness >= target:
            done = {"t_hours": t, "probe_f": probe_f}
            break

    return {
        "points": points,
        "wrap": wrap,
        "drop": drop,
        "done": done,
        "milestones": milestones,
    }
