"""Strict Pydantic schemas for the School Meal Planner agent and tools."""

from typing import Literal

from pydantic import BaseModel, Field


class PantryItem(BaseModel):
    """Normalized food item available at home."""

    name: str = Field(..., description="Normalized lowercase ingredient name.")
    quantity: str = Field(default="1 unit", description="Amount or count available.")
    is_perishable: bool = Field(
        default=False, description="True for fresh produce, dairy, or cooked proteins."
    )
    expires_soon: bool = Field(
        default=False, description="True if the item should be prioritized first."
    )


class InventoryNormalizeResult(BaseModel):
    """Output schema for items_inventory_normalize."""

    status: Literal["ok", "empty_needs_confirmation", "ambiguous_needs_clarification"]
    items: list[PantryItem] = Field(default_factory=list)
    ambiguous_items: list[str] = Field(default_factory=list)
    guided_message: str = Field(
        ..., description="Actionable instruction or clarifying question for the LLM."
    )


class KidProfile(BaseModel):
    """Anonymized persistent profile for a school-aged child (10-15 years old)."""

    profile_id: str = Field(
        default="kid_profile_1",
        description="Synthetic ID only; never store real child names.",
    )
    age_years: int = Field(default=12, ge=10, le=15)
    allergies: list[str] = Field(default_factory=list)
    likes: list[str] = Field(default_factory=list)
    dislikes: list[str] = Field(default_factory=list)


class DailyMeal(BaseModel):
    """Single school day meal pairing one main meal and one fruit."""

    day: Literal["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
    main_meal: str = Field(..., description="Main lunchbox-friendly meal.")
    fruit: str = Field(..., description="One fresh fruit serving.")
    ingredients: list[str] = Field(
        ..., description="All ingredients needed for this day's meal."
    )
    uses_pantry_items: list[str] = Field(
        default_factory=list,
        description="Subset of ingredients already available at home.",
    )


class WeeklyMealPlan(BaseModel):
    """Complete Monday-Friday school meal plan."""

    week_id: str = Field(..., description="ISO week identifier, e.g. 2026-W52.")
    meals: list[DailyMeal] = Field(..., min_length=5, max_length=5)
    notes: str = Field(default="", description="Optional preparation notes.")


class GroceryListResult(BaseModel):
    """Deterministic missing-ingredients grocery list."""

    missing_items: list[str] = Field(default_factory=list)
    covered_by_pantry: list[str] = Field(default_factory=list)
    total_missing_count: int = 0


class PolicyValidationResult(BaseModel):
    """Result from school safety and policy guardrails."""

    is_valid: bool
    violations: list[str] = Field(default_factory=list)
    guided_recovery: str = Field(
        default="",
        description="Recovery instructions for the planner if violations exist.",
    )
