# DECISIONS

## a. How does the code choose between competing duties?

**Where and in what order.** `choose_plan` in `polaris/core.py`. It drops every duty that `duty_problems` rejects, then scores the empty plan, every legal single duty, and every legal pair of duties. It keeps the plan with the smallest key `(-legs covered, crews used, total waiting time, sorted duty IDs)`. In plain words: cover the most legs; if tied, use fewer crews; if still tied, wait less between consecutive legs inside the duties (`duty_wait`). The duty IDs only make the output reproducible.

**Why it is exact.** With at most two crews and the README's stated limit of 12 duties, there are `1 + 12 + 66 = 79` candidate subsets. Illegal duties are removed first and overlapping pairs are skipped, but every feasible plan among them is scored, so a better combination cannot be skipped. A leg can appear only once because a pair is considered only if `set(first.leg_ids).isdisjoint(second.leg_ids)`. The validator checks the same rule independently (`seen_legs` in `validate_plan`, error "covered by both"), and `plan_day` runs it on the planner's own output.

**Can it miss a better plan?** Not under the current rules. The assumption that makes it exact is the two-crew limit. That limit is built into the loops (`combinations(legal, 2)`) and is not read from `MAX_CREWS`; only the validator uses the constant. If the limit became three, the planner would need a code change, or it would never consider three-duty plans. The 12-duty limit is not enforced in code, but it only affects speed, not correctness. `SelectionTest` covers the ranking order and the greedy trap.

## b. A small example of my own (`examples/written_example.json`)

Duties: `P1 = [L1, L2]` and `P2 = [L1, L3]`. They share `L1`, so only one can be chosen. I change one time: `L1` arrives at 45 instead of 30.

| | Chosen | Covered / uncovered | Numbers |
| --- | --- | --- | --- |
| Before | P1 | L1, L2 / L3 | L1 arrives 30, L2 departs 45, L3 departs 70. P1 connection = 45 − 30 = 15 min. P2 connection = 70 − 30 = 40 min. |
| After | P2 | L1, L3 / L2 | L1 arrives 45. P1 connection = 45 − 45 = 0 min. P2 connection = 70 − 45 = 25 min. |

**Why P1 won before.** Both duties were legal, covered 2 legs and used 1 crew. P1 waits 15 min and P2 waits 40 min, so least waiting picks P1.

**The rule that forces the switch.** The 15-minute minimum connection. P1 met the minimum exactly, so a 15-minute delay takes it to 0. `duty_problems` now reports `connection L1->L2 leaves 0 min, needs 15`, and P1 is removed before ranking.

**Why P2 is still legal.** Its connection is 25 min (at least 15), L1 ends at B and L3 starts at B, and its span is 85 − 0 = 85 min (at most 90).

## c. One design choice and an alternative

**Chosen:** exhaustive enumeration with one ranking key. **Set aside:** a greedy, longest-duty-first planner. Greedy is wrong: in the trap case `P1 = [L1, L2, L3]` covers 3 legs but blocks `P2 = [L1, L4]` and `P3 = [L2, L5]`, which together cover 4. At 79 candidates there is no speed reason to accept a wrong answer, and one key keeps the ranking easy to test.

**Test that catches a mistake:** `SelectionTest.test_greedy_longest_duty_first_loses_coverage` (`tests/test_planner.py`). It requires `("P2", "P3")` covering 4 legs with `L3` uncovered. A greedy planner returns `("P1",)` covering 3, so the `selected` and `covered` assertions fail. A planner that forgot to try pairs fails the same way. The second half of that test only calls `choose_plan` with `P1` alone, so the first half does the catching.

**A wider net:** `test_seeded_random_cases_are_valid_and_exact` (`tests/test_selection_properties.py`). It compares 120 seeded random problems against an independent reference. It would catch a missing disjointness check or a wrong wait sum. It would not catch a misread rule, because the reference uses the same enumeration idea. The `DutyRulesTest` boundary tests cover that gap.
