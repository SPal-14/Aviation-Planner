"""Command-line entry point: plan an input file, or validate a plan file."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import load_problem
from .pipeline import plan_day
from .validate import validate_output


def _read_json(path: str) -> object:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValueError(f"cannot read {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path} is not valid JSON: {exc}") from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="polaris-planner",
        description="Plan two crews over proposed duties and validate the result.",
    )
    parser.add_argument("input", help="path to the input JSON file")
    parser.add_argument(
        "--out",
        metavar="PATH",
        help="write the planner output here instead of stdout",
    )
    parser.add_argument(
        "--validate",
        metavar="PLAN_JSON",
        help="validate an existing output document instead of planning",
    )
    parser.add_argument(
        "--pretty",
        action="store_true",
        help="indent JSON output (ignored with --validate)",
    )
    args = parser.parse_args(argv)

    try:
        problem = load_problem(_read_json(args.input))
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.validate:
        try:
            output = _read_json(args.validate)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        errors = validate_output(output, problem)
        if errors:
            print(f"INVALID: {args.validate}", file=sys.stderr)
            for error in errors:
                print(f"  - {error}", file=sys.stderr)
            return 1
        print(f"VALID: {args.validate} is feasible and correctly reported")
        return 0

    result = plan_day(problem)
    text = json.dumps(result, indent=2 if args.pretty else None)
    if args.out:
        try:
            Path(args.out).write_text(text + "\n", encoding="utf-8")
        except OSError as exc:
            print(f"error: cannot write {args.out}: {exc}", file=sys.stderr)
            return 2
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
