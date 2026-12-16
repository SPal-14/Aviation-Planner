"""End-to-end checks of the command-line runner."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "polaris", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


class CliTest(unittest.TestCase):
    def test_planning_matches_the_checked_in_output(self):
        result = run(str(EXAMPLES / "example_input.json"))
        self.assertEqual(result.returncode, 0, result.stderr)
        expected = json.loads((EXAMPLES / "example_output.json").read_text())
        self.assertEqual(json.loads(result.stdout), expected)

    def test_validate_accepts_the_checked_in_output(self):
        result = run(
            str(EXAMPLES / "example_input.json"),
            "--validate",
            str(EXAMPLES / "example_output.json"),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("VALID", result.stdout)

    def test_validate_rejects_an_illegal_plan(self):
        bad = {
            "plans": [
                {
                    "snapshot": "base",
                    "selected": ["P1", "P1"],
                    "uncovered": [],
                    "status": "COMPLETE",
                }
            ]
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as handle:
            json.dump(bad, handle)
            path = handle.name
        try:
            result = run(
                str(EXAMPLES / "example_input.json"), "--validate", path
            )
        finally:
            Path(path).unlink(missing_ok=True)

        self.assertEqual(result.returncode, 1)
        self.assertIn("INVALID", result.stderr)
        self.assertIn("duplicate duty ID", result.stderr)


if __name__ == "__main__":
    unittest.main()
