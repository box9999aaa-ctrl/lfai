"""Limitation period (исковая давность): general three years, interrupted by acknowledgement."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from lfai_calc.models import (
    Acknowledgement,
    LimitationResult,
    LimitationStatus,
    Obligation,
)
from lfai_calc.params import LIMITATION_CRITICAL_DAYS, LIMITATION_YEARS


def add_years(value: date, years: int) -> date:
    """Same calendar date ``years`` later; 29 Feb falls back to 28 Feb in non-leap years."""
    try:
        return value.replace(year=value.year + years)
    except ValueError:
        return value.replace(year=value.year + years, day=28)


def limitation_for(
    obligation: Obligation,
    outstanding: Decimal,
    acknowledgements: tuple[Acknowledgement, ...],
    as_of: date,
) -> LimitationResult:
    """Deadline = trigger date + 3 years, where the trigger is the due date or the last
    acknowledgement made *before* the period had already run out (a late acknowledgement does
    not revive an expired claim)."""
    years = int(LIMITATION_YEARS.value)
    trigger = obligation.due_date
    interruptions: list[date] = []
    relevant = sorted(
        a.date
        for a in acknowledgements
        if a.obligation_id in (None, obligation.id) and a.date > obligation.due_date
    )
    for ack in relevant:
        if ack <= add_years(trigger, years):
            trigger = ack
            interruptions.append(ack)

    if outstanding <= 0:
        return LimitationResult(
            obligation_id=obligation.id,
            status="paid",
            start_trigger=trigger,
            deadline=None,
            remaining_days=None,
            interrupted_on=tuple(interruptions),
        )

    deadline = add_years(trigger, years)
    remaining = (deadline - as_of).days
    status: LimitationStatus
    if remaining < 0:
        status = "expired"
    elif remaining <= LIMITATION_CRITICAL_DAYS:
        status = "critical"
    else:
        status = "ok"
    return LimitationResult(
        obligation_id=obligation.id,
        status=status,
        start_trigger=trigger,
        deadline=deadline,
        remaining_days=remaining,
        interrupted_on=tuple(interruptions),
    )
