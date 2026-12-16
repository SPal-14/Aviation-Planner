# Polaris Aviation day planner

An exact planner for the "Plan a day with two crews" assignment: check the
proposed duties, choose the best two-crew plan, replan after each delay, and
validate the result before returning it.

Standard library only. Tested on Python 3.14; needs 3.10 or newer.

## Commands

Run these from this directory.

```bash
# Plan the supplied example and print the JSON document.
python3 -m polaris examples/example_input.json --pretty

# Write the result to a file instead of stdout.
python3 -m polaris examples/example_input.json --out plan.json

# Validate an existing plan document against the same input.
python3 -m polaris examples/example_input.json --validate examples/example_output.json

# Run the test suite.
python3 -m unittest discover -s tests -t . -v
```

Exit codes: `0` planned or valid, `1` the plan document was rejected,
`2` the input or a file could not be read.

## How it chooses between competing duties

The selection lives in `polaris/core.py`:

- `duty_problems(duty, timetable)` returns every reason a duty cannot be
  flown, or an empty list if it is legal.
- `choose_plan(problem, timetable)` does the actual choosing.

For each timetable, `choose_plan` first drops every illegal duty. It then
enumerates every subset of zero, one or two legal duties whose legs are
pairwise disjoint, and keeps the subset with the smallest key:

```
(-legs covered, crews used, total waiting time, sorted duty IDs)
```

That is the assignment's ranking: cover the most legs, then use fewer crews,
then minimise waiting time between consecutive legs inside the chosen duties.
The final component only makes otherwise-acceptable ties reproducible; the
output sorts `selected` IDs, and `uncovered` follows the input leg order.

Why this is exact: with at most 12 duties there are only `1 + 12 + 66 = 79`
candidate subsets. The search checks all of them, so it cannot miss a better
combination for these limits. The disjointness test enforces "a leg can appear
only once in the chosen plan", and illegal duties are never considered.

The greedy alternative fails. In
`tests/test_planner.py::SelectionTest::test_greedy_longest_duty_first_loses_coverage`,
`P1` is the longest duty with three legs, but taking it blocks both two-leg
duties that share its legs. `P2 + P3` covers four legs and wins; a
longest-duty-first planner stops at three.

Replanning is in `polaris/pipeline.py::plan_day`: it plans `base`, then applies
each update in order to a copy of the timetable and plans again. Updates
accumulate, so snapshot `u3` includes `u1`, `u2` and `u3`. A duty that was legal
can become illegal, and is dropped for that snapshot.

## Validator

`polaris/validate.py` is callable on its own and does not call the planner:

- `validate_plan(plan, problem)` checks one plan entry.
- `validate_output(output, problem)` checks plan count, snapshot order and
  every entry.

Checks: snapshot label, known and unique duty IDs, the two-crew limit, no leg
covered twice, every selected duty legal for that snapshot's timetable, the
`uncovered` list is exactly the omitted legs with no duplicates, and `status`
is `COMPLETE` only when nothing is omitted. It checks feasibility and reporting
only, so a legal but suboptimal plan passes. `plan_day` runs
`validate_output` on its own result and raises if anything is wrong.

## Output

The planner prints one JSON document with one entry per snapshot: `base`
first, then one per update in input order.

```json
{"plans": [
  {"snapshot": "base", "selected": ["P1", "P4"], "uncovered": [], "status": "COMPLETE"},
  {"snapshot": "delay-L3", "selected": ["P2", "P4"], "uncovered": ["L3"], "status": "PARTIAL"}
]}
```

`selected` and `uncovered` may be in any order; this implementation sorts
`selected` and keeps `uncovered` in input leg order. `status` is `COMPLETE`
exactly when `uncovered` is empty, including an empty timetable.

## Assignment coverage

| Rubric area | Where it is covered |
| --- | --- |
| Duty rules (20) | `polaris/core.py::duty_problems` and `duty_wait`; `DutyRulesTest` covers 15/14-minute connections, 90/91-minute spans, the single-leg span, station mismatches and the 1–3-leg limit |
| Plan selection (30) | `choose_plan` enumerates all feasible 0/1/2-duty subsets and ranks `(-legs, crews, wait)`; `SelectionTest` covers coverage, crew and wait tie-breaks plus the greedy trap; `SelectionPropertyTest` checks 120 seeded random cases against an independent enumeration |
| Replanning and validation (20) | `timetable_at` accumulates updates; `plan_day` plans every snapshot and self-validates; `validate.py` checks label, IDs, crew limit, overlaps, legality, uncovered and status; `ReplanningTest` and `ValidatorTest` |
| Tests and reproducibility (10) | 43 standard-library tests, no dependencies, checked-in example output, end-to-end CLI tests |
| Written answer (20) | `DECISIONS.md` — the candidate-authored prose; the scaffold lists every required point |

## Layout

```
polaris/
  core.py        model, duty rules, exact selection, timetable snapshots
  validate.py    independent plan and document validation
  pipeline.py    plan base + every update, then self-validate
  cli.py         command-line runner
tests/
  test_planner.py             rules, boundaries, greedy trap, replanning, written example
  test_validator.py           every validation check
  test_selection_properties.py seeded random exactness checks
  test_cli.py                 end-to-end command-line checks
examples/
  example_input.json        the pack's example
  example_output.json       this planner's output for it
  written_example.json      the small before/after example for DECISIONS.md
```

## Assumptions

- Each proposed duty is used at most once; a duplicate ID in `selected` is
  rejected.
- "Overlap" means the same leg appearing in two selected duties. Crews are
  independent, so two duties may run at the same clock time.
- Updates change `depart` and `arrive` only; origin and destination stay fixed.
- Input is well formed as promised by the assignment. Structural problems
  (duplicate leg IDs, unknown legs, a duty with four legs) fail early with a
  clear `ValueError` instead of producing a quiet wrong answer.
- The only tie-break beyond the assignment's rules is lexicographic duty ID,
  for reproducible output.

## DECISIONS.md

The assignment requires `DECISIONS.md` to be written by the candidate without
AI drafting. The file here is a fill-in outline with prompts, not an answer.
Replace every prompt with your own words before submitting.
