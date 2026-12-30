"""Pantry inventory normalization and deterministic missing-ingredient diffing."""

import re

from meal_planner.observability.logger import get_structured_logger, log_intent, log_outcome
from meal_planner.observability.tracing import get_tracer
from meal_planner.schemas import GroceryListResult, InventoryNormalizeResult, PantryItem

_LOGGER = get_structured_logger("meal_planner.tools.pantry")
_TRACER = get_tracer()

_AMBIGUOUS_TERMS = {
    "leftovers",
    "something",
    "stuff",
    "some cheese",
    "some meat",
    "some fruit",
    "things",
    "various",
}

_PERISHABLE_KEYWORDS = {
    "milk",
    "cheese",
    "yogurt",
    "chicken",
    "turkey",
    "beef",
    "fish",
    "spinach",
    "lettuce",
    "tomato",
    "apple",
    "banana",
    "berry",
    "berries",
    "strawberries",
    "grapes",
    "avocado",
    "bread",
    "egg",
    "eggs",
}


def items_inventory_normalize(
    raw_inventory_text: str,
    confirmed_empty_pantry: bool = False,
) -> dict:
    """Parse raw user pantry text into structured items with perishability flags.

    Args:
        raw_inventory_text: Free-text description of food currently at home.
        confirmed_empty_pantry: Set True only after the parent confirms via HITL
            that they want to proceed with an empty pantry.

    Returns:
        Serialized InventoryNormalizeResult dict containing normalized items or
        guided recovery instructions when the input is empty or ambiguous.
    """
    with _TRACER.start_as_current_span("tool.items_inventory_normalize"):
        log_intent(
            _LOGGER,
            "pantry_inventory_agent",
            "items_inventory_normalize",
            {"confirmed_empty_pantry": confirmed_empty_pantry},
        )
        cleaned = (raw_inventory_text or "").strip()

        if not cleaned:
            if confirmed_empty_pantry:
                result = InventoryNormalizeResult(
                    status="ok",
                    items=[],
                    guided_message=(
                        "Proceeding with confirmed empty pantry. All planned meal "
                        "ingredients will be added to the grocery list."
                    ),
                )
                log_outcome(
                    _LOGGER,
                    "pantry_inventory_agent",
                    "items_inventory_normalize",
                    "ok_empty_confirmed",
                )
                return result.model_dump()

            result = InventoryNormalizeResult(
                status="empty_needs_confirmation",
                items=[],
                guided_message=(
                    "No pantry items were provided. Pause using HITL and ask the "
                    "parent to confirm whether to proceed with an empty pantry "
                    "(putting all ingredients on the grocery list) or list items at home."
                ),
            )
            log_outcome(
                _LOGGER,
                "pantry_inventory_agent",
                "items_inventory_normalize",
                "needs_hitl_empty_confirmation",
            )
            return result.model_dump()

        raw_tokens = [
            tok.strip().lower()
            for tok in re.split(r"[,;\n]+", cleaned)
            if tok.strip()
        ]
        ambiguous = [
            tok for tok in raw_tokens if tok in _AMBIGUOUS_TERMS or tok.startswith("some ")
        ]
        if ambiguous:
            result = InventoryNormalizeResult(
                status="ambiguous_needs_clarification",
                items=[],
                ambiguous_items=ambiguous,
                guided_message=(
                    f"Ambiguous items detected: {', '.join(ambiguous)}. Ask the parent "
                    "to clarify exact food names and approximate quantities before planning."
                ),
            )
            log_outcome(
                _LOGGER,
                "pantry_inventory_agent",
                "items_inventory_normalize",
                "ambiguous_items",
                {"count": len(ambiguous)},
            )
            return result.model_dump()

        items: list[PantryItem] = []
        for token in raw_tokens:
            expiring = any(
                hint in token for hint in ("expiring", "old", "half", "open", "ripe")
            )
            normalized_name = re.sub(
                r"\b(expiring|soon|half a bag of|half|open|ripe)\b", "", token
            ).strip()
            normalized_name = re.sub(r"\s+", " ", normalized_name) or token
            is_perishable = any(kw in normalized_name for kw in _PERISHABLE_KEYWORDS)
            items.append(
                PantryItem(
                    name=normalized_name,
                    quantity="available",
                    is_perishable=is_perishable,
                    expires_soon=expiring or is_perishable,
                )
            )

        result = InventoryNormalizeResult(
            status="ok",
            items=items,
            guided_message=f"Normalized {len(items)} pantry items successfully.",
        )
        log_outcome(
            _LOGGER,
            "pantry_inventory_agent",
            "items_inventory_normalize",
            "ok",
            {"item_count": len(items)},
        )
        return result.model_dump()


def items_missing_ingredients_generate(
    planned_ingredients: list[str],
    pantry_items: list[str],
) -> dict:
    """Deterministically diff planned meal ingredients against normalized pantry items.

    Args:
        planned_ingredients: All ingredients required for the 5-day meal plan.
        pantry_items: Normalized ingredient names already available at home.

    Returns:
        Serialized GroceryListResult dict with missing items and pantry-covered items.
    """
    with _TRACER.start_as_current_span("tool.items_missing_ingredients_generate"):
        log_intent(
            _LOGGER,
            "pantry_inventory_agent",
            "items_missing_ingredients_generate",
            {
                "planned_count": len(planned_ingredients),
                "pantry_count": len(pantry_items),
            },
        )
        pantry_set = {item.strip().lower() for item in pantry_items if item.strip()}
        unique_planned = sorted(
            {item.strip().lower() for item in planned_ingredients if item.strip()}
        )

        covered: list[str] = []
        missing: list[str] = []
        for ingredient in unique_planned:
            if any(p in ingredient or ingredient in p for p in pantry_set):
                covered.append(ingredient)
            else:
                missing.append(ingredient)

        result = GroceryListResult(
            missing_items=missing,
            covered_by_pantry=covered,
            total_missing_count=len(missing),
        )
        log_outcome(
            _LOGGER,
            "pantry_inventory_agent",
            "items_missing_ingredients_generate",
            "ok",
            {"missing_count": len(missing), "covered_count": len(covered)},
        )
        return result.model_dump()
