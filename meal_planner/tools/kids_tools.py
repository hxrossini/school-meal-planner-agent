"""Tools for reading and asynchronously updating anonymized kid profiles."""

import asyncio

from meal_planner.memory.store import (
    get_kid_profile,
    save_kid_profile_sync,
    update_kid_profile_async,
)
from meal_planner.observability.logger import get_structured_logger, log_intent, log_outcome
from meal_planner.observability.tracing import get_tracer
from meal_planner.schemas import KidProfile

_LOGGER = get_structured_logger("meal_planner.tools.kids")
_TRACER = get_tracer()


def kid_profile_preferences_get(profile_id: str = "kid_profile_1") -> dict:
    """Read the anonymized kid profile (age 10-15, allergies, likes, dislikes).

    Args:
        profile_id: Synthetic profile identifier (defaults to "kid_profile_1").

    Returns:
        Serialized KidProfile dict from persistent storage.
    """
    with _TRACER.start_as_current_span("tool.kid_profile_preferences_get"):
        log_intent(
            _LOGGER,
            "kids_agent",
            "kid_profile_preferences_get",
            {"profile_id": profile_id},
        )
        profile = get_kid_profile(profile_id=profile_id)
        log_outcome(
            _LOGGER,
            "kids_agent",
            "kid_profile_preferences_get",
            "ok",
            {"profile_id": profile.profile_id},
        )
        return profile.model_dump()


def kid_profile_preferences_update(
    profile_id: str = "kid_profile_1",
    add_likes: list[str] | None = None,
    add_dislikes: list[str] | None = None,
    add_allergies: list[str] | None = None,
) -> dict:
    """Schedule an asynchronous update to the anonymized kid profile after plan approval.

    Args:
        profile_id: Synthetic profile identifier (never a real child name).
        add_likes: New liked foods to record.
        add_dislikes: New disliked foods to avoid in future weeks.
        add_allergies: New allergies to enforce as hard constraints.

    Returns:
        Status dict confirming the background memory update was scheduled or applied.
    """
    with _TRACER.start_as_current_span("tool.kid_profile_preferences_update"):
        log_intent(
            _LOGGER,
            "kids_agent",
            "kid_profile_preferences_update",
            {"profile_id": profile_id},
        )
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(
                update_kid_profile_async(
                    profile_id=profile_id,
                    add_likes=add_likes,
                    add_dislikes=add_dislikes,
                    add_allergies=add_allergies,
                )
            )
            mode = "scheduled_async"
        except RuntimeError:
            current = get_kid_profile(profile_id)
            merged = KidProfile(
                profile_id=current.profile_id,
                age_years=current.age_years,
                allergies=sorted(set(current.allergies).union(add_allergies or [])),
                likes=sorted(set(current.likes).union(add_likes or [])),
                dislikes=sorted(set(current.dislikes).union(add_dislikes or [])),
            )
            save_kid_profile_sync(merged)
            mode = "applied_sync_fallback"

        log_outcome(
            _LOGGER,
            "kids_agent",
            "kid_profile_preferences_update",
            mode,
            {"profile_id": profile_id},
        )
        return {"status": mode, "profile_id": profile_id}
