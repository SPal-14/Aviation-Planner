"""Seeded random checks that selection is exact and every result validates.

These do not replace the hand-written cases; they guard against subtle
selection bugs across many timetables. The reference key is computed with a
separate, deliberately simple enumeration.
"""

from __future__ import annotations

import random
import unittest
from itertools import combinations

from polaris import (
    duty_problems,
    duty_wait,
    load_problem,
    plan_day,
    timetable_at,
    validate_output,
)


def random_problem(rng: random.Random):
    stations = ["A", "B", "C", "D"]
    legs = []
    for index in range(rng.randint(1, 8)):
        origin = rng.choice(stations)
        destination = rng.choice([s for s in stations if s != origin])
        depart = rng.randint(0, 240)
        arrive = depart + rng.randint(1, 90)
        legs.append(
            {
                "id": f"L{index + 1}",
                "origin": origin,
                "destination": destination,
                "depart": depart,
                "arrive": arrive,
            }
        )

    leg_ids = [leg["id"] for leg in legs]
    proposals = {}
    for index in range(rng.randint(1, 8)):
        size = rng.randint(1, min(3, len(leg_ids)))
        proposals[f"P{index + 1}"] = rng.sample(leg_ids, size)

    updates = []
    for index in range(rng.randint(0, 3)):
        leg = rng.choice(legs)
        depart = rng.randint(0, 240)
        arrive = depart + rng.randint(1, 90)
        updates.append(
            {
                "name": f"u{index + 1}",
                "leg": leg["id"],
                "depart": depart,
                "arrive": arrive,
            }
        )

    return load_problem(
        {"legs": legs, "proposals": proposals, "updates": updates}
    )


def reference_key(problem, timetable):
    """Best (legs, crews, wait) key by a flat enumeration of all subsets."""
    legal = [
        duty
        for duty in problem.duties.values()
        if not duty_problems(duty, timetable)
    ]
    best = None
    for size in (0, 1, 2):
        for subset in combinations(legal, size):
            used = {leg_id for duty in subset for leg_id in duty.leg_ids}
            if sum(len(duty.leg_ids) for duty in subset) != len(used):
                continue  # a leg may appear only once
            key = (
                -len(used),
                len(subset),
                sum(duty_wait(duty, timetable) for duty in subset),
            )
            if best is None or key < best:
                best = key
    return best


class SelectionPropertyTest(unittest.TestCase):
    def test_seeded_random_cases_are_valid_and_exact(self):
        rng = random.Random(20261216)
        for case in range(120):
            problem = random_problem(rng)
            output = plan_day(problem)

            self.assertEqual(
                validate_output(output, problem), [], f"case {case}"
            )
            self.assertEqual(
                len(output["plans"]),
                len(problem.snapshot_names),
                f"case {case}",
            )

            for snapshot, entry in zip(problem.snapshot_names, output["plans"]):
                timetable = timetable_at(problem, snapshot)
                duties = [problem.duties[duty_id] for duty_id in entry["selected"]]
                covered = {
                    leg_id for duty in duties for leg_id in duty.leg_ids
                }
                key = (
                    -len(covered),
                    len(duties),
                    sum(duty_wait(duty, timetable) for duty in duties),
                )
                self.assertEqual(
                    key,
                    reference_key(problem, timetable),
                    f"case {case} snapshot {snapshot}",
                )


if __name__ == "__main__":
    unittest.main()
