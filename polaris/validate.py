"""Validator for planner output.

The validator is intentionally independent of :func:`polaris.core.choose_plan`:
it re-resolves the timetable from the snapshot label and re-checks the rules.
It answers "is this a feasible plan, reported correctly?" and never "is this
the best plan?", so a legal but suboptimal plan passes.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .core import (
    MAX_CREWS,
    STATUS_COMPLETE,
    STATUS_PARTIAL,
    Duty,
    Problem,
    duty_problems,
    timetable_at,
)


def validate_plan(plan: Mapping[str, Any], problem: Problem) -> list[str]:
    """Return every reason ``plan`` is not a feasible, correctly reported plan.

    An empty list means the plan passes.
    """
    if not isinstance(plan, Mapping):
        return ["plan must be a JSON object"]

    errors: list[str] = []
    snapshot = plan.get("snapshot")
    if not isinstance(snapshot, str):
        return ["snapshot must be a string"]

    try:
        timetable = timetable_at(problem, snapshot)
    except KeyError as exc:
        return [str(exc.args[0])]

    duties: list[Duty] = []
    selected = plan.get("selected")
    if not isinstance(selected, list) or not all(
        isinstance(duty_id, str) for duty_id in selected
    ):
        errors.append("selected must be a list of duty ID strings")
    else:
        if len(set(selected)) != len(selected):
            errors.append("selected contains a duplicate duty ID")
        if len(selected) > MAX_CREWS:
            errors.append(
                f"selected uses {len(selected)} crews, limit is {MAX_CREWS}"
            )

        seen_legs: dict[str, str] = {}
        for duty_id in selected:
            duty = problem.duties.get(duty_id)
            if duty is None:
                errors.append(f"unknown duty ID {duty_id!r}")
                continue
            duties.append(duty)
            for leg_id in duty.leg_ids:
                if leg_id in seen_legs:
                    errors.append(
                        f"leg {leg_id} is covered by both "
                        f"{seen_legs[leg_id]} and {duty_id}"
                    )
                else:
                    seen_legs[leg_id] = duty_id

        for duty in duties:
            for reason in duty_problems(duty, timetable):
                errors.append(f"duty {duty.id} is not legal: {reason}")

    covered = {leg_id for duty in duties for leg_id in duty.leg_ids}
    expected_uncovered = [
        leg_id for leg_id in timetable if leg_id not in covered
    ]

    uncovered = plan.get("uncovered")
    if not isinstance(uncovered, list) or not all(
        isinstance(leg_id, str) for leg_id in uncovered
    ):
        errors.append("uncovered must be a list of leg ID strings")
    else:
        if len(set(uncovered)) != len(uncovered):
            errors.append("uncovered lists a leg more than once")
        for leg_id in uncovered:
            if leg_id not in timetable:
                errors.append(f"uncovered contains unknown leg {leg_id!r}")
        if sorted(uncovered) != sorted(expected_uncovered):
            missing = sorted(set(expected_uncovered) - set(uncovered))
            extra = sorted(set(uncovered) - set(expected_uncovered))
            detail = []
            if missing:
                detail.append(f"missing {missing}")
            if extra:
                detail.append(f"extra {extra}")
            errors.append(
                "uncovered does not match the legs left out of the plan"
                + (f" ({', '.join(detail)})" if detail else "")
            )

    status = plan.get("status")
    expected_status = (
        STATUS_COMPLETE if not expected_uncovered else STATUS_PARTIAL
    )
    if status not in (STATUS_COMPLETE, STATUS_PARTIAL):
        errors.append(f"status must be {STATUS_COMPLETE!r} or {STATUS_PARTIAL!r}")
    elif status != expected_status:
        errors.append(f"status is {status!r}, expected {expected_status!r}")

    return errors


def validate_output(output: Mapping[str, Any], problem: Problem) -> list[str]:
    """Validate a whole planner document: label order and every plan."""
    if not isinstance(output, Mapping):
        return ["output must be a JSON object"]

    plans = output.get("plans")
    if not isinstance(plans, list):
        return ["output must contain a 'plans' list"]

    expected_snapshots = problem.snapshot_names
    errors: list[str] = []
    if len(plans) != len(expected_snapshots):
        errors.append(
            f"expected {len(expected_snapshots)} plans, found {len(plans)}"
        )

    for index, plan in enumerate(plans):
        label = f"plans[{index}]"
        if index < len(expected_snapshots):
            expected = expected_snapshots[index]
            found = plan.get("snapshot") if isinstance(plan, Mapping) else None
            if found != expected:
                errors.append(
                    f"{label}: snapshot should be {expected!r}, found {found!r}"
                )
        for message in validate_plan(plan, problem):
            errors.append(f"{label}: {message}")

    return errors
