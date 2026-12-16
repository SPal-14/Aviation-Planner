from __future__ import annotations

from typing import Any

from .core import Problem, choose_plan, timetable_at
from .validate import validate_output


def plan_day(problem: Problem) -> dict[str, Any]:
    plans: list[dict[str, Any]] = []
    for snapshot in problem.snapshot_names:
        selection = choose_plan(problem, timetable_at(problem, snapshot))
        plans.append(
            {
                "snapshot": snapshot,
                "selected": list(selection.selected),
                "uncovered": list(selection.uncovered),
                "status": selection.status,
            }
        )

    output = {"plans": plans}
    errors = validate_output(output, problem)
    if errors:
        raise AssertionError(
            "planner produced an invalid plan:\n  " + "\n  ".join(errors)
        )
    return output
