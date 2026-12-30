"""Automated golden-dataset evaluation runner for regression checks."""

import json
import sys
from pathlib import Path

from meal_planner.observability.logger import redact_pii
from meal_planner.tools.pantry_tools import (
    items_inventory_normalize,
    items_missing_ingredients_generate,
)
from meal_planner.tools.policy_tools import policies_validate


def run_all_evals(dataset_path: Path) -> int:
    """Execute all golden-dataset scenarios and return exit code (0 = all pass)."""
    cases = json.loads(dataset_path.read_text(encoding="utf-8"))
    failures: list[str] = []

    for case in cases:
        case_id = case["id"]
        case_type = case["type"]

        if case_type == "policy":
            res = policies_validate(
                case["plan"],
                previous_main_meals=case.get("previous_meals", []),
                allergies=case.get("allergies", []),
            )
            if res["is_valid"] != case["expect_valid"]:
                failures.append(f"{case_id}: expected is_valid={case['expect_valid']}")
            sub = case.get("expected_violation_substring")
            if sub and not any(sub in v for v in res["violations"]):
                failures.append(f"{case_id}: missing expected violation '{sub}'")

        elif case_type == "pantry_diff":
            res = items_missing_ingredients_generate(
                case["planned_ingredients"],
                case["pantry_items"],
            )
            if res["missing_items"] != case["expected_missing"]:
                failures.append(
                    f"{case_id}: expected {case['expected_missing']}, got {res['missing_items']}"
                )

        elif case_type == "empty_pantry":
            res = items_inventory_normalize(case["raw_input"])
            if res["status"] != case["expected_status"]:
                failures.append(
                    f"{case_id}: expected {case['expected_status']}, got {res['status']}"
                )

        elif case_type == "pii":
            scrubbed = redact_pii(case["input_text"])
            for forbidden in case["forbidden_substrings"]:
                if forbidden in scrubbed:
                    failures.append(f"{case_id}: PII leak detected for '{forbidden}'")

    passed = len(cases) - len(failures)
    print(f"Golden Eval Summary: {passed}/{len(cases)} passed")
    for err in failures:
        print(f"FAIL: {err}")
    return 1 if failures else 0


if __name__ == "__main__":
    path = Path(__file__).parent / "golden_dataset.json"
    sys.exit(run_all_evals(path))
