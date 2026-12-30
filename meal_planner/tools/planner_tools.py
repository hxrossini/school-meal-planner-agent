"""Tools for retrieving previous meal plans, requesting HITL approval, and saving plans."""

from meal_planner.memory.store import get_previous_weekly_plan, save_weekly_plan
from meal_planner.observability.logger import get_structured_logger, log_intent, log_outcome
from meal_planner.observability.tracing import get_tracer
from meal_planner.schemas import WeeklyMealPlan

_LOGGER = get_structured_logger("meal_planner.tools.planner")
_TRACER = get_tracer()


def meal_plan_week_previous_get() -> dict:
    """Retrieve the most recently approved weekly meal plan to avoid meal repeats.

    Returns:
        Dict containing the previous WeeklyMealPlan or a message if none exists yet.
    """
    with _TRACER.start_as_current_span("tool.meal_plan_week_previous_get"):
        log_intent(_LOGGER, "weekly_meal_planner_agent", "meal_plan_week_previous_get")
        previous = get_previous_weekly_plan()
        if previous is None:
            log_outcome(
                _LOGGER,
                "weekly_meal_planner_agent",
                "meal_plan_week_previous_get",
                "empty",
            )
            return {
                "found": False,
                "previous_main_meals": [],
                "message": "No previous weekly meal plan found.",
            }

        mains = [meal.main_meal for meal in previous.meals]
        log_outcome(
            _LOGGER,
            "weekly_meal_planner_agent",
            "meal_plan_week_previous_get",
            "ok",
            {"week_id": previous.week_id},
        )
        return {
            "found": True,
            "week_id": previous.week_id,
            "previous_main_meals": mains,
            "plan": previous.model_dump(),
        }


def meal_plan_approval_request(
    draft_plan: dict,
    draft_grocery_list: list[str],
) -> dict:
    """Pause execution and present the draft 5-day plan and grocery list for HITL approval.

    Args:
        draft_plan: Validated WeeklyMealPlan dictionary for Monday through Friday.
        draft_grocery_list: Missing ingredients list generated from the draft plan.

    Returns:
        HITL pause payload instructing the agent to wait for explicit parent approval.
    """
    with _TRACER.start_as_current_span("tool.meal_plan_approval_request"):
        log_intent(_LOGGER, "weekly_meal_planner_agent", "meal_plan_approval_request")
        try:
            validated = WeeklyMealPlan.model_validate(draft_plan)
        except Exception as exc:
            log_outcome(
                _LOGGER,
                "weekly_meal_planner_agent",
                "meal_plan_approval_request",
                "invalid_schema",
            )
            return {
                "status": "error",
                "guided_recovery": (
                    f"Draft plan failed schema validation ({exc}). Ensure exactly 5 "
                    "days (Monday-Friday), each with main_meal, fruit, and ingredients."
                ),
            }

        log_outcome(
            _LOGGER,
            "weekly_meal_planner_agent",
            "meal_plan_approval_request",
            "awaiting_parent_approval",
            {"week_id": validated.week_id},
        )
        return {
            "status": "awaiting_parent_approval",
            "draft_plan": validated.model_dump(),
            "draft_grocery_list": draft_grocery_list,
            "instruction": (
                "STOP and present the draft 5-day meal plan and draft grocery list to "
                "the parent. Ask for explicit approval or requested swaps before calling "
                "meal_plan_week_save_approved."
            ),
        }


def meal_plan_week_save_approved(
    plan: dict,
    parent_approved: bool = False,
) -> dict:
    """Save the finalized weekly meal plan to persistent storage after parent approval.

    Args:
        plan: Complete WeeklyMealPlan dictionary for Monday through Friday.
        parent_approved: Must be True only after the parent explicitly approves.

    Returns:
        Confirmation dict on success, or guided recovery error if not yet approved.
    """
    with _TRACER.start_as_current_span("tool.meal_plan_week_save_approved"):
        log_intent(
            _LOGGER,
            "weekly_meal_planner_agent",
            "meal_plan_week_save_approved",
            {"parent_approved": parent_approved},
        )
        if not parent_approved:
            log_outcome(
                _LOGGER,
                "weekly_meal_planner_agent",
                "meal_plan_week_save_approved",
                "blocked_missing_hitl",
            )
            return {
                "status": "blocked",
                "guided_recovery": (
                    "Cannot save an unapproved meal plan. Call meal_plan_approval_request "
                    "first and wait for explicit parent confirmation."
                ),
            }

        validated = WeeklyMealPlan.model_validate(plan)
        save_weekly_plan(validated)
        log_outcome(
            _LOGGER,
            "weekly_meal_planner_agent",
            "meal_plan_week_save_approved",
            "saved",
            {"week_id": validated.week_id},
        )
        return {
            "status": "saved",
            "week_id": validated.week_id,
            "message": "Approved weekly meal plan saved to persistent storage.",
        }
