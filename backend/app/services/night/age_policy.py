"""Age bounds on series and night tables."""
from __future__ import annotations

from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.night.entity import NightOccurrence, NightSeries, NightTable
from app.domain.shared.entity import NightTableStatus
from app.domain.user.entity import User


def validate_series_age_bounds(
    min_age: Optional[int], max_age: Optional[int]
) -> None:
    if min_age is not None and (min_age < 0 or min_age > 99):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Series min_age must be between 0 and 99",
        )
    if max_age is not None and (max_age < 0 or max_age > 99):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Series max_age must be between 0 and 99",
        )
    if (
        min_age is not None
        and max_age is not None
        and min_age > max_age
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Series min_age cannot exceed max_age",
        )


def resolve_session_ages_for_series_copy(
    series: NightSeries,
    *,
    min_age: Optional[int],
    max_age: Optional[int],
) -> tuple[Optional[int], Optional[int]]:
    """Clamp copied session ages into the target series band."""
    if series.max_age is not None and min_age is not None and min_age > series.max_age:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Previous session minimum age exceeds this series maximum age",
        )
    if series.min_age is not None and max_age is not None and max_age < series.min_age:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Previous session maximum age is below this series minimum age",
        )
    eff_min = min_age
    eff_max = max_age
    if series.min_age is not None:
        if eff_min is None:
            eff_min = series.min_age
        else:
            eff_min = max(eff_min, series.min_age)
    if series.max_age is not None:
        if eff_max is None:
            eff_max = series.max_age
        else:
            eff_max = min(eff_max, series.max_age)
    validate_table_age_against_series(series, min_age=eff_min, max_age=eff_max)
    return eff_min, eff_max


def validate_table_age_against_series(
    series: NightSeries,
    *,
    min_age: Optional[int],
    max_age: Optional[int],
) -> None:
    if series.min_age is not None:
        if min_age is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This series requires a minimum age on each session",
            )
        if min_age < series.min_age:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Session min_age must be at least {series.min_age}",
            )
    if series.max_age is not None:
        if max_age is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This series requires a maximum age on each session",
            )
        if max_age > series.max_age:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Session max_age cannot exceed {series.max_age}",
            )
    if min_age is not None and max_age is not None and min_age > max_age:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="min_age cannot exceed max_age",
        )


async def assert_series_age_update_allowed(
    db: AsyncSession,
    series: NightSeries,
    *,
    new_min: Optional[int],
    new_max: Optional[int],
) -> None:
    validate_series_age_bounds(new_min, new_max)
    effective_min = new_min if new_min is not None else series.min_age
    effective_max = new_max if new_max is not None else series.max_age
    if effective_min is None and effective_max is None:
        return
    active_statuses = (
        NightTableStatus.DRAFT.value,
        NightTableStatus.PUBLISHED.value,
        NightTableStatus.SESSION_COMPLETED.value,
        NightTableStatus.COMPLETED.value,
    )
    result = await db.execute(
        select(NightTable.min_age, NightTable.max_age)
        .join(NightOccurrence, NightTable.occurrence_id == NightOccurrence.id)
        .where(
            NightOccurrence.series_id == series.id,
            NightTable.status.in_(active_statuses),
        )
    )
    for table_min, table_max in result.all():
        if effective_min is not None and table_min is not None and table_min < effective_min:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An active session has a lower minimum age than the new series bound",
            )
        if effective_max is not None and table_max is not None and table_max > effective_max:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An active session has a higher maximum age than the new series bound",
            )


def user_meets_table_age(
    user: User,
    *,
    min_age: Optional[int],
    max_age: Optional[int],
) -> tuple[bool, Optional[str]]:
    """Return (ok, error_detail)."""
    if min_age is None and max_age is None:
        return True, None
    age = user.get_age()
    if age is None:
        return False, "birth_date_required"
    if min_age is not None and age < min_age:
        return False, "under_min_age"
    if max_age is not None and age > max_age:
        return False, "over_max_age"
    return True, None


def assert_user_meets_table_age(
    user: User,
    *,
    min_age: Optional[int],
    max_age: Optional[int],
) -> None:
    ok, code = user_meets_table_age(user, min_age=min_age, max_age=max_age)
    if ok:
        return
    if code == "birth_date_required":
        bounds = []
        if min_age is not None:
            bounds.append(f"minimum age of {min_age}")
        if max_age is not None:
            bounds.append(f"maximum age of {max_age}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "This table has age limits. "
                "Please update your profile with your birth date."
            ),
        )
    if code == "under_min_age":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"You must be at least {min_age} years old to join this table",
        )
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=f"You must be at most {max_age} years old to join this table",
    )