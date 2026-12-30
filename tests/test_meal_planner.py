"""Unit tests for schemas, deterministic tools, HITL gates, memory, and PII redaction."""

import pytest

from meal_planner.memory.store import (
    compact_conversation_history,
    update_kid_profile_async,
)
from meal_planner.observability.logger import redact_pii
from meal_planner.tools.kids_tools import kid_profile_preferences_get
from meal_planner.tools.pantry_tools import (
    items_inventory_normalize,
    items_missing_ingredients_generate,
)
from meal_planner.tools.planner_tools import (
    meal_plan_approval_request,
    meal_plan_week_previous_get,
    meal_plan_week_save_approved,
)
from meal_planner.tools.policy_tools import policies_validate


def _sample_plan(week_id: str = "2026-W52", monday_main: str = "Turkey Pita Wrap") -> dict:
    return {
        "week_id": week_id,
        "meals": [
            {
                "day": "Monday",
                "main_meal": monday_main,
                "fruit": "Apple slices",
                "ingredients": ["pita", "turkey", "spinach", "apple"],
                "uses_pantry_items": ["spinach"],
            },
            {
                "day": "Tuesday",
                "main_meal": "Pesto Pasta Bowl",
                "fruit": "Grapes",
                "ingredients": ["pasta", "pesto", "grapes"],
                "uses_pantry_items": ["pasta"],
            },
            {
                "day": "Wednesday",
                "main_meal": "Chicken Rice Bento",
                "fruit": "Mandarin orange",
                "ingredients": ["chicken", "rice", "orange"],
                "uses_pantry_items": ["rice"],
            },
            {
                "day": "Thursday",
                "main_meal": "Black Bean Quesadilla",
                "fruit": "Banana",
                "ingredients": ["tortilla", "black beans", "cheddar", "banana"],
                "uses_pantry_items": ["cheddar"],
            },
            {
                "day": "Friday",
                "main_meal": "Hummus Veggie Rollup",
                "fruit": "Strawberries",
                "ingredients": ["tortilla", "hummus", "cucumber", "strawberries"],
                "uses_pantry_items": [],
            },
        ],
    }


def test_inventory_normalize_empty_and_ambiguous() -> None:
    empty = items_inventory_normalize("")
    assert empty["status"] == "empty_needs_confirmation"

    confirmed = items_inventory_normalize("", confirmed_empty_pantry=True)
    assert confirmed["status"] == "ok"
    assert confirmed["items"] == []

    ambiguous = items_inventory_normalize("leftovers, some cheese, apples")
    assert ambiguous["status"] == "ambiguous_needs_clarification"
    assert "leftovers" in ambiguous["ambiguous_items"]


def test_missing_ingredients_deterministic_diff() -> None:
    diff = items_missing_ingredients_generate(
        planned_ingredients=["spinach", "turkey", "apple", "pasta"],
        pantry_items=["spinach", "pasta"],
    )
    assert diff["missing_items"] == ["apple", "turkey"]
    assert diff["covered_by_pantry"] == ["pasta", "spinach"]
    assert diff["total_missing_count"] == 2


def test_policy_guardrail_blocks_condiments_and_repeats() -> None:
    bad_plan = _sample_plan()
    bad_plan["meals"][0]["ingredients"].append("mayonnaise")
    res = policies_validate(bad_plan, previous_main_meals=["Chicken Rice Bento"])
    assert res["is_valid"] is False
    assert any("mayonnaise" in v for v in res["violations"])
    assert any("repeats a meal" in v for v in res["violations"])

    good_plan = _sample_plan()
    ok = policies_validate(good_plan, previous_main_meals=["Beef Taco Bowl"])
    assert ok["is_valid"] is True


def test_hitl_gate_and_persistence(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("MEAL_PLANNER_DB_PATH", str(tmp_path / "test.db"))
    plan = _sample_plan()

    blocked = meal_plan_week_save_approved(plan, parent_approved=False)
    assert blocked["status"] == "blocked"

    approval = meal_plan_approval_request(plan, ["turkey", "apple"])
    assert approval["status"] == "awaiting_parent_approval"

    saved = meal_plan_week_save_approved(plan, parent_approved=True)
    assert saved["status"] == "saved"

    prev = meal_plan_week_previous_get()
    assert prev["found"] is True
    assert "Turkey Pita Wrap" in prev["previous_main_meals"]


@pytest.mark.asyncio
async def test_async_kid_profile_update(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("MEAL_PLANNER_DB_PATH", str(tmp_path / "test.db"))
    await update_kid_profile_async(
        profile_id="kid_profile_1",
        add_likes=["turkey wrap"],
        add_dislikes=["olives"],
        add_allergies=["peanuts"],
    )
    profile = kid_profile_preferences_get("kid_profile_1")
    assert "peanuts" in profile["allergies"]
    assert "olives" in profile["dislikes"]


def test_pii_redaction_and_compaction() -> None:
    raw = "My 12-year-old Leo goes to Oakridge Middle School at 123 Maple Street."
    scrubbed = redact_pii(raw)
    assert "Leo" not in scrubbed
    assert "Oakridge Middle School" not in scrubbed
    assert "123 Maple Street" not in scrubbed

    turns = [{"role": "user", "content": f"turn {i}"} for i in range(10)]
    compacted = compact_conversation_history(turns, max_recent_turns=4)
    assert len(compacted) == 5
    assert compacted[0]["role"] == "system"
