from __future__ import annotations

import json
import unittest
from pathlib import Path

from polaris import (
    Duty,
    choose_plan,
    duty_problems,
    duty_wait,
    load_problem,
    plan_day,
    timetable_at,
)

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


def make_leg(
    leg_id: str, origin: str, destination: str, depart: int, arrive: int
) -> dict:
    return {
        "id": leg_id,
        "origin": origin,
        "destination": destination,
        "depart": depart,
        "arrive": arrive,
    }


def make_problem(legs, proposals, updates=None):
    return load_problem(
        {"legs": legs, "proposals": proposals, "updates": updates or []}
    )


def selected_at(problem, snapshot: str):
    return choose_plan(problem, timetable_at(problem, snapshot))


class WorkedExampleTest(unittest.TestCase):
    def setUp(self):
        self.problem = load_problem(
            json.loads((EXAMPLES / "example_input.json").read_text())
        )

    def test_matches_worked_example(self):
        self.assertEqual(
            plan_day(self.problem),
            {
                "plans": [
                    {
                        "snapshot": "base",
                        "selected": ["P1", "P4"],
                        "uncovered": [],
                        "status": "COMPLETE",
                    },
                    {
                        "snapshot": "delay-L3",
                        "selected": ["P2", "P4"],
                        "uncovered": ["L3"],
                        "status": "PARTIAL",
                    },
                ]
            },
        )

    def test_p1_is_legal_at_base_and_illegal_after_the_delay(self):
        base = timetable_at(self.problem, "base")
        delayed = timetable_at(self.problem, "delay-L3")
        p1 = self.problem.duties["P1"]

        self.assertEqual(duty_problems(p1, base), [])
        self.assertTrue(
            any("spans 95" in reason for reason in duty_problems(p1, delayed))
        )

    def test_wait_is_only_between_consecutive_legs(self):
        base = timetable_at(self.problem, "base")
        self.assertEqual(duty_wait(self.problem.duties["P1"], base), 30)
        self.assertEqual(duty_wait(self.problem.duties["P4"], base), 15)


class DutyRulesTest(unittest.TestCase):
    def test_three_leg_duty_at_exact_span_boundary_is_legal(self):
        problem = make_problem(
            [
                make_leg("L1", "A", "B", 0, 20),
                make_leg("L2", "B", "C", 35, 55),
                make_leg("L3", "C", "D", 70, 90),
            ],
            {"P1": ["L1", "L2", "L3"]},
        )
        self.assertEqual(duty_problems(problem.duties["P1"], problem.legs), [])

    def test_span_one_minute_over_limit_is_illegal(self):
        problem = make_problem(
            [
                make_leg("L1", "A", "B", 0, 20),
                make_leg("L2", "B", "C", 35, 55),
                make_leg("L3", "C", "D", 70, 91),
            ],
            {"P1": ["L1", "L2", "L3"]},
        )
        reasons = duty_problems(problem.duties["P1"], problem.legs)
        self.assertTrue(any("spans 91" in reason for reason in reasons), reasons)

    def test_connection_at_exact_minimum_is_legal(self):
        problem = make_problem(
            [
                make_leg("L1", "A", "B", 0, 20),
                make_leg("L2", "B", "C", 35, 45),
            ],
            {"P1": ["L1", "L2"]},
        )
        self.assertEqual(duty_problems(problem.duties["P1"], problem.legs), [])

    def test_connection_one_minute_short_is_illegal(self):
        problem = make_problem(
            [
                make_leg("L1", "A", "B", 0, 20),
                make_leg("L2", "B", "C", 34, 45),
            ],
            {"P1": ["L1", "L2"]},
        )
        reasons = duty_problems(problem.duties["P1"], problem.legs)
        self.assertTrue(
            any("leaves 14 min" in reason for reason in reasons), reasons
        )

    def test_single_leg_span_boundary(self):
        exact = make_problem([make_leg("L1", "A", "B", 0, 90)], {"P1": ["L1"]})
        over = make_problem([make_leg("L1", "A", "B", 0, 91)], {"P1": ["L1"]})
        self.assertEqual(duty_problems(exact.duties["P1"], exact.legs), [])
        self.assertTrue(duty_problems(over.duties["P1"], over.legs))

    def test_station_mismatch_is_illegal(self):
        problem = make_problem(
            [
                make_leg("L1", "A", "B", 0, 20),
                make_leg("L2", "C", "D", 35, 55),
            ],
            {"P1": ["L1", "L2"]},
        )
        reasons = duty_problems(problem.duties["P1"], problem.legs)
        self.assertTrue(
            any("does not meet at one station" in reason for reason in reasons),
            reasons,
        )

    def test_duty_cannot_have_four_legs(self):
        problem = make_problem(
            [
                make_leg("L1", "A", "B", 0, 10),
                make_leg("L2", "B", "C", 25, 35),
                make_leg("L3", "C", "D", 50, 60),
                make_leg("L4", "D", "E", 75, 85),
            ],
            {"P1": ["L1", "L2", "L3"]},
        )
        four_legs = Duty("P4", ("L1", "L2", "L3", "L4"))
        reasons = duty_problems(four_legs, problem.legs)
        self.assertTrue(
            any("expected 1-3" in reason for reason in reasons), reasons
        )


class SelectionTest(unittest.TestCase):
    def test_greedy_longest_duty_first_loses_coverage(self):
        legs = [
            make_leg("L1", "A", "B", 0, 20),
            make_leg("L2", "B", "C", 35, 55),
            make_leg("L3", "C", "D", 70, 90),
            make_leg("L4", "B", "E", 40, 60),
            make_leg("L5", "C", "F", 70, 85),
        ]
        proposals = {
            "P1": ["L1", "L2", "L3"],
            "P2": ["L1", "L4"],
            "P3": ["L2", "L5"],
        }

        best = selected_at(make_problem(legs, proposals), "base")
        self.assertEqual(best.selected, ("P2", "P3"))
        self.assertEqual(best.covered, 4)
        self.assertEqual(best.uncovered, ("L3",))

        greedy = selected_at(make_problem(legs, {"P1": ["L1", "L2", "L3"]}), "base")
        self.assertEqual(greedy.covered, 3)
        self.assertGreater(best.covered, greedy.covered)

    def test_fewer_crews_wins_a_coverage_tie(self):
        problem = make_problem(
            [
                make_leg("L1", "A", "B", 0, 20),
                make_leg("L2", "B", "C", 35, 55),
            ],
            {
                "P1": ["L1", "L2"],
                "P2": ["L1"],
                "P3": ["L2"],
            },
        )
        best = selected_at(problem, "base")
        self.assertEqual(best.selected, ("P1",))
        self.assertEqual(best.covered, 2)

    def test_least_wait_wins_a_remaining_tie(self):
        first = make_problem(
            [
                make_leg("L1", "A", "B", 0, 20),
                make_leg("L2", "B", "C", 35, 55),
                make_leg("L3", "B", "D", 50, 70),
            ],
            {"P1": ["L1", "L2"], "P2": ["L1", "L3"]},
        )
        self.assertEqual(selected_at(first, "base").selected, ("P1",))

        swapped = make_problem(
            [
                make_leg("L1", "A", "B", 0, 20),
                make_leg("L2", "B", "C", 50, 70),
                make_leg("L3", "B", "D", 40, 60),
            ],
            {"P1": ["L1", "L2"], "P2": ["L1", "L3"]},
        )
        self.assertEqual(selected_at(swapped, "base").selected, ("P2",))

    def test_illegal_duties_are_never_selected(self):
        problem = make_problem(
            [make_leg("L1", "A", "B", 0, 120)],
            {"P1": ["L1"]},
        )
        best = selected_at(problem, "base")
        self.assertEqual(best.selected, ())
        self.assertEqual(best.uncovered, ("L1",))
        self.assertEqual(best.status, "PARTIAL")

    def test_empty_timetable_is_complete(self):
        problem = make_problem([], {})
        self.assertEqual(
            plan_day(problem),
            {
                "plans": [
                    {
                        "snapshot": "base",
                        "selected": [],
                        "uncovered": [],
                        "status": "COMPLETE",
                    }
                ]
            },
        )

    def test_no_proposals_leaves_every_leg_uncovered(self):
        problem = make_problem(
            [
                make_leg("L1", "A", "B", 0, 20),
                make_leg("L2", "B", "C", 35, 55),
            ],
            {},
        )
        self.assertEqual(
            plan_day(problem),
            {
                "plans": [
                    {
                        "snapshot": "base",
                        "selected": [],
                        "uncovered": ["L1", "L2"],
                        "status": "PARTIAL",
                    }
                ]
            },
        )


class ReplanningTest(unittest.TestCase):
    def test_update_invalidates_the_previous_choice(self):
        problem = load_problem(
            json.loads((EXAMPLES / "example_input.json").read_text())
        )
        before, after = plan_day(problem)["plans"]

        self.assertEqual(before["selected"], ["P1", "P4"])
        self.assertEqual(before["status"], "COMPLETE")
        self.assertNotIn("P1", after["selected"])
        self.assertEqual(after["selected"], ["P2", "P4"])
        self.assertEqual(after["uncovered"], ["L3"])

    def test_updates_accumulate_in_order(self):
        problem = make_problem(
            [make_leg("L1", "A", "B", 0, 20)],
            {},
            [
                {"name": "u1", "leg": "L1", "depart": 0, "arrive": 25},
                {"name": "u2", "leg": "L1", "depart": 0, "arrive": 30},
            ],
        )
        self.assertEqual(timetable_at(problem, "base")["L1"].arrive, 20)
        self.assertEqual(timetable_at(problem, "u1")["L1"].arrive, 25)
        self.assertEqual(timetable_at(problem, "u2")["L1"].arrive, 30)
        self.assertEqual(timetable_at(problem, "u2")["L1"].origin, "A")

    def test_output_has_one_plan_per_snapshot(self):
        problem = make_problem(
            [make_leg("L1", "A", "B", 0, 20)],
            {"P1": ["L1"]},
            [
                {"name": "u1", "leg": "L1", "depart": 0, "arrive": 25},
                {"name": "u2", "leg": "L1", "depart": 0, "arrive": 30},
            ],
        )
        self.assertEqual(
            [plan["snapshot"] for plan in plan_day(problem)["plans"]],
            ["base", "u1", "u2"],
        )

    def test_no_updates_produces_only_the_base_plan(self):
        problem = make_problem(
            [make_leg("L1", "A", "B", 0, 20)],
            {"P1": ["L1"]},
        )
        self.assertEqual(
            plan_day(problem),
            {
                "plans": [
                    {
                        "snapshot": "base",
                        "selected": ["P1"],
                        "uncovered": [],
                        "status": "COMPLETE",
                    }
                ]
            },
        )

    def test_no_proposals_with_updates_still_reports_each_snapshot(self):
        problem = make_problem(
            [make_leg("L1", "A", "B", 0, 20)],
            {},
            [{"name": "u1", "leg": "L1", "depart": 0, "arrive": 25}],
        )
        self.assertEqual(
            plan_day(problem),
            {
                "plans": [
                    {
                        "snapshot": "base",
                        "selected": [],
                        "uncovered": ["L1"],
                        "status": "PARTIAL",
                    },
                    {
                        "snapshot": "u1",
                        "selected": [],
                        "uncovered": ["L1"],
                        "status": "PARTIAL",
                    },
                ]
            },
        )

    def test_an_illegal_duty_can_become_legal_after_an_update(self):
        problem = make_problem(
            [make_leg("L1", "A", "B", 0, 100)],
            {"P1": ["L1"]},
            [{"name": "u1", "leg": "L1", "depart": 0, "arrive": 90}],
        )
        self.assertEqual(
            plan_day(problem),
            {
                "plans": [
                    {
                        "snapshot": "base",
                        "selected": [],
                        "uncovered": ["L1"],
                        "status": "PARTIAL",
                    },
                    {
                        "snapshot": "u1",
                        "selected": ["P1"],
                        "uncovered": [],
                        "status": "COMPLETE",
                    },
                ]
            },
        )


class WrittenExampleTest(unittest.TestCase):
    def setUp(self):
        self.problem = load_problem(
            json.loads((EXAMPLES / "written_example.json").read_text())
        )

    def test_one_delay_switches_the_chosen_duty(self):
        before, after = plan_day(self.problem)["plans"]

        self.assertEqual(before["selected"], ["P1"])
        self.assertEqual(before["uncovered"], ["L3"])
        self.assertEqual(after["selected"], ["P2"])
        self.assertEqual(after["uncovered"], ["L2"])

    def test_the_switch_is_the_fifteen_minute_connection_rule(self):
        before = timetable_at(self.problem, "base")
        after = timetable_at(self.problem, "delay-L1")

        l1_before, l2, l3 = before["L1"], before["L2"], before["L3"]
        l1_after = after["L1"]

        self.assertEqual(l2.depart - l1_before.arrive, 15)
        self.assertEqual(duty_problems(self.problem.duties["P1"], before), [])

        self.assertEqual(l2.depart - l1_after.arrive, 0)
        reasons = duty_problems(self.problem.duties["P1"], after)
        self.assertTrue(
            any("leaves 0 min" in reason for reason in reasons), reasons
        )

        self.assertEqual(l3.depart - l1_after.arrive, 25)
        self.assertEqual(duty_problems(self.problem.duties["P2"], after), [])


if __name__ == "__main__":
    unittest.main()
