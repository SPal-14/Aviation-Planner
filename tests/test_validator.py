"""Tests for the separately callable validator."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from polaris import load_problem, plan_day, validate_output, validate_plan

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


def plan(snapshot="base", selected=None, uncovered=None, status="COMPLETE"):
    return {
        "snapshot": snapshot,
        "selected": [] if selected is None else selected,
        "uncovered": [] if uncovered is None else uncovered,
        "status": status,
    }


class ValidatorTest(unittest.TestCase):
    def setUp(self):
        self.problem = load_problem(
            json.loads((EXAMPLES / "example_input.json").read_text())
        )

    def test_planner_output_is_valid(self):
        self.assertEqual(validate_output(plan_day(self.problem), self.problem), [])

    def test_legal_but_suboptimal_plan_is_accepted(self):
        # P2 + P4 covers four legs instead of five; that is still feasible.
        candidate = plan(
            selected=["P2", "P4"], uncovered=["L3"], status="PARTIAL"
        )
        self.assertEqual(validate_plan(candidate, self.problem), [])

    def test_rejects_overlapping_duties(self):
        candidate = plan(
            selected=["P1", "P3"],
            uncovered=["L4", "L5"],
            status="PARTIAL",
        )
        errors = validate_plan(candidate, self.problem)
        self.assertTrue(
            any("covered by both" in error for error in errors), errors
        )

    def test_rejects_more_than_two_crews(self):
        candidate = plan(selected=["P1", "P2", "P4"])
        errors = validate_plan(candidate, self.problem)
        self.assertTrue(any("limit is 2" in error for error in errors), errors)

    def test_rejects_duplicate_duty(self):
        candidate = plan(selected=["P1", "P1"])
        errors = validate_plan(candidate, self.problem)
        self.assertTrue(any("duplicate duty ID" in error for error in errors), errors)

    def test_rejects_unknown_duty(self):
        candidate = plan(selected=["P9"])
        errors = validate_plan(candidate, self.problem)
        self.assertTrue(any("unknown duty ID" in error for error in errors), errors)

    def test_rejects_wrong_uncovered_list(self):
        candidate = plan(
            selected=["P1", "P4"], uncovered=["L1"], status="PARTIAL"
        )
        errors = validate_plan(candidate, self.problem)
        self.assertTrue(
            any("uncovered does not match" in error for error in errors), errors
        )

    def test_rejects_duplicate_uncovered_entry(self):
        candidate = plan(
            selected=["P1", "P4"], uncovered=["L1", "L1"], status="PARTIAL"
        )
        errors = validate_plan(candidate, self.problem)
        self.assertTrue(
            any("more than once" in error for error in errors), errors
        )

    def test_rejects_malformed_selected(self):
        candidate = {
            "snapshot": "base",
            "selected": "P1",
            "uncovered": [],
            "status": "COMPLETE",
        }
        errors = validate_plan(candidate, self.problem)
        self.assertTrue(
            any("selected must be a list" in error for error in errors), errors
        )

    def test_rejects_malformed_uncovered(self):
        candidate = {
            "snapshot": "base",
            "selected": ["P1", "P4"],
            "uncovered": "L3",
            "status": "PARTIAL",
        }
        errors = validate_plan(candidate, self.problem)
        self.assertTrue(
            any("uncovered must be a list" in error for error in errors), errors
        )

    def test_rejects_wrong_status(self):
        candidate = plan(selected=["P1", "P4"], uncovered=[], status="PARTIAL")
        errors = validate_plan(candidate, self.problem)
        self.assertTrue(any("expected 'COMPLETE'" in error for error in errors), errors)

    def test_rejects_complete_status_when_legs_are_missing(self):
        candidate = plan(
            selected=["P2", "P4"], uncovered=["L3"], status="COMPLETE"
        )
        errors = validate_plan(candidate, self.problem)
        self.assertTrue(any("expected 'PARTIAL'" in error for error in errors), errors)

    def test_rejects_duty_that_became_illegal_after_update(self):
        # P1 spans 95 minutes once L3 arrives at 95.
        candidate = plan(
            snapshot="delay-L3",
            selected=["P1", "P4"],
            uncovered=[],
            status="COMPLETE",
        )
        errors = validate_plan(candidate, self.problem)
        self.assertTrue(any("spans 95" in error for error in errors), errors)

    def test_rejects_unknown_snapshot(self):
        candidate = plan(snapshot="nope")
        errors = validate_plan(candidate, self.problem)
        self.assertTrue(any("unknown snapshot" in error for error in errors), errors)

    def test_rejects_wrong_snapshot_order(self):
        output = {
            "plans": [
                plan(snapshot="delay-L3", selected=["P2", "P4"], uncovered=["L3"], status="PARTIAL"),
                plan(snapshot="base", selected=["P1", "P4"], status="COMPLETE"),
            ]
        }
        errors = validate_output(output, self.problem)
        self.assertTrue(
            any("snapshot should be 'base'" in error for error in errors), errors
        )

    def test_rejects_missing_plan(self):
        output = {"plans": [plan(selected=["P1", "P4"])]}
        errors = validate_output(output, self.problem)
        self.assertTrue(any("expected 2 plans" in error for error in errors), errors)

    def test_accepts_empty_timetable(self):
        empty = load_problem({"legs": [], "proposals": {}, "updates": []})
        output = {
            "plans": [plan(selected=[], uncovered=[], status="COMPLETE")]
        }
        self.assertEqual(validate_output(output, empty), [])

    def test_rejects_non_plan_input(self):
        self.assertTrue(validate_output({"plans": "nope"}, self.problem))


if __name__ == "__main__":
    unittest.main()
