"""ADK multi-agent definition and strategic model routing."""

from google.adk.agents import LlmAgent

from meal_planner.config.secrets import configure_runtime_credentials
from meal_planner.observability.tracing import init_tracing
from meal_planner.prompts import (
    COORDINATOR_INSTRUCTION,
    KIDS_AGENT_INSTRUCTION,
    PANTRY_AGENT_INSTRUCTION,
    VALIDATOR_AGENT_INSTRUCTION,
    WEEKLY_PLANNER_INSTRUCTION,
)
from meal_planner.tools.kids_tools import (
    kid_profile_preferences_get,
    kid_profile_preferences_update,
)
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

configure_runtime_credentials()
init_tracing()

pantry_inventory_agent = LlmAgent(
    name="pantry_inventory_agent",
    model="gemini-4-hydrogen",
    description=(
        "Parses messy user fridge/pantry inventory and deterministically generates "
        "the missing-ingredients grocery list."
    ),
    instruction=PANTRY_AGENT_INSTRUCTION,
    tools=[items_inventory_normalize, items_missing_ingredients_generate],
)

kids_agent = LlmAgent(
    name="kids_agent",
    model="gemini-4-hydrogen",
    description=(
        "Reads and asynchronously updates anonymized kid profiles (ages 10-15, "
        "allergies, likes, dislikes)."
    ),
    instruction=KIDS_AGENT_INSTRUCTION,
    tools=[kid_profile_preferences_get, kid_profile_preferences_update],
)

weekly_meal_planner_agent = LlmAgent(
    name="weekly_meal_planner_agent",
    model="gemini-4-neon",
    description=(
        "Solves the 5-day Monday-Friday school meal planning constraint problem, "
        "requests HITL approval, and saves approved plans."
    ),
    instruction=WEEKLY_PLANNER_INSTRUCTION,
    tools=[
        meal_plan_week_previous_get,
        meal_plan_approval_request,
        meal_plan_week_save_approved,
    ],
)

validator_agent = LlmAgent(
    name="validator_agent",
    model="gemini-4-hydrogen",
    description=(
        "Validates draft weekly meal plans against school condiment bans, "
        "allergies, and no-repeat policies."
    ),
    instruction=VALIDATOR_AGENT_INSTRUCTION,
    tools=[policies_validate],
)

coordinator_agent = LlmAgent(
    name="coordinator_agent",
    model="gemini-4-hydrogen",
    description=(
        "Root coordinator that routes between pantry, kids profile, weekly "
        "meal planner, and school policy validator sub-agents."
    ),
    instruction=COORDINATOR_INSTRUCTION,
    sub_agents=[
        pantry_inventory_agent,
        kids_agent,
        weekly_meal_planner_agent,
        validator_agent,
    ],
)

root_agent = coordinator_agent
