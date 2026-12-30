"""School safety and policy guardrail validation tool."""

from meal_planner.observability.logger import get_structured_logger, log_intent, log_outcome
from meal_planner.observability.tracing import get_tracer
from meal_planner.schemas import PolicyValidationResult, WeeklyMealPlan

_LOGGER = get_structured_logger("meal_planner.tools.policy")
_TRACER = get_tracer()

PROHIBITED_CONDIMENTS = {"mayonnaise", "mayo", "mustard", "ketchup"}


def policies_validate(
    plan: dict,
    previous_main_meals: list[str] | None = None,
    allergies: list[str] | None = None,
) -> dict:
    """Validate a draft 5-day meal plan against school rules, repeats, and allergies.

    Args:
        plan: Draft WeeklyMealPlan dictionary to validate.
        previous_main_meals: Main meals from last week that must not be repeated.
        allergies: Kid allergies that must not appear in any meal or ingredient.

    Returns:
        Serialized PolicyValidationResult dict with violations and recovery hints.
    """
    with _TRACER.start_as_current_span("tool.policies_validate"):
        log_intent(_LOGGER, "validator_agent", "policies_validate")
        violations: list[str] = []

        try:
            validated_plan = WeeklyMealPlan.model_validate(plan)
        except Exception as exc:
            result = PolicyValidationResult(
                is_valid=False,
                violations=[f"Invalid meal plan structure: {exc}"],
                guided_recovery=(
                    "Fix the plan structure so it contains 5 days (Monday-Friday), "
                    "each with main_meal, fruit, and ingredients."
                ),
            )
            log_outcome(
                _LOGGER,
                "validator_agent",
                "policies_validate",
                "failed_schema",
            )
            return result.model_dump()

        prev_set = {m.strip().lower() for m in (previous_main_meals or []) if m.strip()}
        allergy_set = {a.strip().lower() for a in (allergies or []) if a.strip()}
        seen_mains: set[str] = set()

        for meal in validated_plan.meals:
            main_lower = meal.main_meal.strip().lower()
            if not meal.fruit.strip():
                violations.append(f"{meal.day}: missing required fruit serving.")

            if main_lower in prev_set:
                violations.append(
                    f"{meal.day}: '{meal.main_meal}' repeats a meal from last week."
                )

            if main_lower in seen_mains:
                violations.append(
                    f"{meal.day}: '{meal.main_meal}' is repeated within the same week."
                )
            seen_mains.add(main_lower)

            combined_text = " ".join([main_lower, *[i.lower() for i in meal.ingredients]])
            for banned in PROHIBITED_CONDIMENTS:
                if banned in combined_text:
                    violations.append(
                        f"{meal.day}: prohibited condiment '{banned}' detected."
                    )

            for allergen in allergy_set:
                if allergen in combined_text:
                    violations.append(
                        f"{meal.day}: allergen '{allergen}' detected."
                    )

        if violations:
            result = PolicyValidationResult(
                is_valid=False,
                violations=violations,
                guided_recovery=(
                    "Replace the flagged meals or ingredients to remove prohibited "
                    "condiments (mayonnaise, mustard, ketchup), allergens, or repeats, "
                    "then call policies_validate again."
                ),
            )
            log_outcome(
                _LOGGER,
                "validator_agent",
                "policies_validate",
                "rejected",
                {"violation_count": len(violations)},
            )
            return result.model_dump()

        result = PolicyValidationResult(is_valid=True)
        log_outcome(_LOGGER, "validator_agent", "policies_validate", "approved")
        return result.model_dump()
