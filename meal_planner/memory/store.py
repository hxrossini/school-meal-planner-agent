"""Persistent SQLite store for anonymized kid profiles, weekly plans, and history compaction."""

import asyncio
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from meal_planner.observability.logger import (
    get_structured_logger,
    log_intent,
    log_outcome,
    redact_payload,
)
from meal_planner.schemas import KidProfile, WeeklyMealPlan

_LOGGER = get_structured_logger("meal_planner.memory")


def _get_db_path() -> Path:
    raw_path = os.getenv("MEAL_PLANNER_DB_PATH", "./data/meal_planner.db")
    path = Path(raw_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(_get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS kid_profiles (
            profile_id TEXT PRIMARY KEY,
            age_years INTEGER NOT NULL,
            allergies_json TEXT NOT NULL,
            likes_json TEXT NOT NULL,
            dislikes_json TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS weekly_meal_plans (
            week_id TEXT PRIMARY KEY,
            plan_json TEXT NOT NULL,
            approved_at TEXT NOT NULL
        )
        """
    )
    conn.commit()
    return conn


def get_kid_profile(profile_id: str = "kid_profile_1") -> KidProfile:
    """Load an anonymized kid profile from persistent storage."""
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM kid_profiles WHERE profile_id = ?",
            (profile_id,),
        ).fetchone()
    if row is None:
        return KidProfile(profile_id=profile_id)
    return KidProfile(
        profile_id=row["profile_id"],
        age_years=row["age_years"],
        allergies=json.loads(row["allergies_json"]),
        likes=json.loads(row["likes_json"]),
        dislikes=json.loads(row["dislikes_json"]),
    )


def save_kid_profile_sync(profile: KidProfile) -> KidProfile:
    """Scrub PII and persist a kid profile synchronously."""
    clean = KidProfile(
        profile_id=profile.profile_id,
        age_years=profile.age_years,
        allergies=redact_payload(profile.allergies),
        likes=redact_payload(profile.likes),
        dislikes=redact_payload(profile.dislikes),
    )
    now = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO kid_profiles (
                profile_id, age_years, allergies_json, likes_json, dislikes_json, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(profile_id) DO UPDATE SET
                age_years = excluded.age_years,
                allergies_json = excluded.allergies_json,
                likes_json = excluded.likes_json,
                dislikes_json = excluded.dislikes_json,
                updated_at = excluded.updated_at
            """,
            (
                clean.profile_id,
                clean.age_years,
                json.dumps(clean.allergies),
                json.dumps(clean.likes),
                json.dumps(clean.dislikes),
                now,
            ),
        )
        conn.commit()
    return clean


async def update_kid_profile_async(
    profile_id: str,
    add_likes: list[str] | None = None,
    add_dislikes: list[str] | None = None,
    add_allergies: list[str] | None = None,
) -> KidProfile:
    """Asynchronously merge and persist preference updates after plan approval."""
    log_intent(
        _LOGGER,
        "memory_store",
        "update_kid_profile_async",
        {"profile_id": profile_id},
    )
    current = await asyncio.to_thread(get_kid_profile, profile_id)
    merged = KidProfile(
        profile_id=current.profile_id,
        age_years=current.age_years,
        allergies=sorted(set(current.allergies).union(add_allergies or [])),
        likes=sorted(set(current.likes).union(add_likes or [])),
        dislikes=sorted(set(current.dislikes).union(add_dislikes or [])),
    )
    saved = await asyncio.to_thread(save_kid_profile_sync, merged)
    log_outcome(
        _LOGGER,
        "memory_store",
        "update_kid_profile_async",
        "success",
        {"profile_id": saved.profile_id},
    )
    return saved


def save_weekly_plan(plan: WeeklyMealPlan) -> None:
    """Scrub PII and save an approved weekly meal plan."""
    clean_payload = redact_payload(plan.model_dump())
    now = datetime.now(timezone.utc).isoformat()
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO weekly_meal_plans (week_id, plan_json, approved_at)
            VALUES (?, ?, ?)
            ON CONFLICT(week_id) DO UPDATE SET
                plan_json = excluded.plan_json,
                approved_at = excluded.approved_at
            """,
            (plan.week_id, json.dumps(clean_payload), now),
        )
        conn.commit()


def get_previous_weekly_plan() -> WeeklyMealPlan | None:
    """Return the most recently approved weekly meal plan, if any."""
    with _connect() as conn:
        row = conn.execute(
            "SELECT plan_json FROM weekly_meal_plans ORDER BY approved_at DESC LIMIT 1"
        ).fetchone()
    if row is None:
        return None
    return WeeklyMealPlan.model_validate(json.loads(row["plan_json"]))


def compact_conversation_history(
    turns: list[dict[str, Any]],
    max_recent_turns: int = 6,
) -> list[dict[str, Any]]:
    """Compact older conversation turns into a concise summary to prevent context bloat."""
    if len(turns) <= max_recent_turns:
        return turns
    older = turns[:-max_recent_turns]
    recent = turns[-max_recent_turns:]
    summary_snippets = [
        f"{t.get('role', 'user')}: {str(t.get('content', ''))[:80]}"
        for t in older
    ]
    compacted_turn = {
        "role": "system",
        "content": "Compacted earlier context: " + " | ".join(summary_snippets),
    }
    return [compacted_turn, *recent]
