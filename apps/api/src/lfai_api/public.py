"""Public calculator: anonymous, rate-limited, stateless.

Nothing the visitor types is stored or logged. The calculation is pure code from
``lfai_calc``; no language model is involved.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Annotated, Any, Literal, Self

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field, model_validator

from lfai_calc import (
    CalcInput,
    CalculationError,
    Obligation,
    Payment,
    PenaltyTerms,
    calculate,
)

# Kazakhstan has observed a single time zone, UTC+5, since 1 March 2024.
KZ_TZ = timezone(timedelta(hours=5))
MIN_DATE = date(2000, 1, 1)
MAX_AMOUNT = Decimal("1000000000000")

DISCLAIMER = (
    "Предварительный расчёт по введённым вами данным. Это не юридическая консультация "
    "и не окончательный расчёт для суда: ставку пени, потолок и сроки определяет договор, "
    "а итоговые документы проверяет и подписывает юрист."
)

Money = Annotated[Decimal, Field(gt=0, le=MAX_AMOUNT, decimal_places=2)]


def today_kz() -> date:
    return datetime.now(tz=UTC).astimezone(KZ_TZ).date()


class PublicCalcRequest(BaseModel):
    debt_amount: Money
    due_date: date
    penalty_rate_percent_per_day: Annotated[Decimal, Field(ge=0, le=100)] | None = None
    penalty_cap_percent: Annotated[Decimal, Field(gt=0, le=1000)] | None = None
    paid_amount: Annotated[Decimal, Field(ge=0, le=MAX_AMOUNT, decimal_places=2)] = Decimal("0")
    paid_date: date | None = None
    plaintiff: Literal["legal_entity", "individual"] = "legal_entity"

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.due_date < MIN_DATE or self.due_date > today_kz() + timedelta(days=3650):
            raise ValueError("due_date is outside the supported range")
        if self.paid_amount > 0 and self.paid_date is None:
            raise ValueError("paid_date is required when paid_amount is given")
        if self.paid_date is not None and self.paid_date < MIN_DATE:
            raise ValueError("paid_date is outside the supported range")
        return self


router = APIRouter(prefix="/api/v1/public", tags=["public"])


@router.post("/calculate")
async def public_calculate(body: PublicCalcRequest, request: Request) -> dict[str, Any]:
    settings = request.app.state.settings
    ip = request.client.host if request.client else "unknown"
    allowed = await request.app.state.rate_limiter.hit(
        f"public-calc:{ip}",
        limit=settings.public_calc_rate_limit_per_minute,
        window_seconds=60,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Слишком много запросов, попробуйте через минуту",
            headers={"Retry-After": "60"},
        )

    payments = (
        (Payment(body.paid_date, body.paid_amount),)
        if body.paid_amount > 0 and body.paid_date
        else ()
    )
    terms = (
        PenaltyTerms(
            body.penalty_rate_percent_per_day,
            cap_percent=body.penalty_cap_percent,
        )
        if body.penalty_rate_percent_per_day
        else None
    )
    try:
        result = calculate(
            CalcInput(
                as_of=today_kz(),
                obligations=(Obligation("debt", body.debt_amount, body.due_date),),
                payments=payments,
                penalty_terms=terms,
                plaintiff=body.plaintiff,
            )
        )
    except CalculationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc

    return {"result": result.to_dict(), "disclaimer": DISCLAIMER}
