# DECISIONS

> **Do not submit this file as-is.** The candidate pack says: *"Write it
> yourself in your own words. Do not use AI to draft or rewrite it."* This file
> is a completion worksheet: it lists what each answer must contain and where
> the evidence is. The sentences have to be yours. Delete this banner and the
> bracketed prompts before submitting.

## Before you write

Run these and read what they print. The answers are much easier to write once
you have seen the behaviour.

```bash
python3 -m polaris examples/example_input.json --pretty
python3 -m polaris examples/written_example.json --pretty
python3 -m unittest tests.test_planner.WrittenExampleTest -v
```

Then read, in this order:

1. `polaris/core.py` — `duty_problems`, `duty_wait`, `choose_plan`
2. `polaris/pipeline.py` — `plan_day`
3. `polaris/validate.py` — `validate_plan`, `validate_output`
4. `README.md` — "How it chooses between competing duties"

Keep the answers short. The pack explicitly welcomes short paragraphs or
bullets. Aim for two or three points per question, not an essay.

## a. How does your code choose between competing duties?

What this answer must contain:

- [ ] The function and file that performs the selection.
- [ ] The order in which candidates are compared, in your own words.
- [ ] Why the search is exhaustive for these input limits: how many duties,
      how many subsets, and what that means for correctness.
- [ ] Where the "a leg can appear only once" rule is enforced.
- [ ] Whether it can miss a better combination. If it cannot, name the
      assumption that makes it exact. If it can, give the concrete case.

Evidence to check while writing:

- `choose_plan` in `polaris/core.py`
- `SelectionTest` in `tests/test_planner.py`
- The candidate subsets are at most `1 + 12 + 66 = 79` for 12 duties.

Draft your answer here in your own words:

-

## b. Create a small example of your own

What this answer must contain:

- [ ] The chosen duty IDs **before** the time change.
- [ ] The chosen duty IDs **after** the time change.
- [ ] The times that matter, with the arithmetic.
- [ ] The rule that forces the switch.
- [ ] What is covered and uncovered on each side.
- [ ] Why the newly chosen duty is still legal after the change.

Evidence to check while writing:

- `examples/written_example.json`
- `tests/test_planner.py::WrittenExampleTest`
- Run the two commands in "Before you write" and compare the two plans.

Do not just copy the JSON. Explain the three numbers that decide the switch and
which rule they violate or satisfy.

Draft your answer here in your own words:

-

## c. One design choice and an alternative

What this answer must contain:

- [ ] One design choice you actually made.
- [ ] One alternative you considered and set aside.
- [ ] Why you chose the one you did: correctness, input size, readability,
      testability, or something else.
- [ ] One test from this submission that would catch a mistake in your chosen
      approach.
- [ ] How that test would fail if the approach were wrong.

Possible choices to write about (pick one, or use your own):

- exhaustive enumeration versus a greedy longest-duty-first planner;
- an independent validator versus trusting the planner's own output;
- copying the timetable for each snapshot versus mutating one timetable;
- explicit legality reasons versus a boolean `is_legal` check.

Draft your answer here in your own words:

-

## Final checks before submitting

- [ ] Every prompt and bracket in this file has been replaced.
- [ ] Every function, file and test name you mention actually exists.
- [ ] The example times were recalculated from the JSON, not copied from this
      worksheet.
- [ ] The prose is yours, not AI-drafted or AI-rewritten.
