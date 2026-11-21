"""Input and output value objects. Frozen, Decimal-only, JSON-friendly via ``to_dict``."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any, Literal

CapScope = Literal["per_obligation", "total_principal"]
Plaintiff = Literal["legal_entity", "individual"]
Procedure = Literal["claim", "court_order"]
LimitationStatus = Literal["paid", "expired", "critical", "ok"]

SUPPORTED_PENALTY_BASES = frozenset({"overdue_amount", "unpaid_installment"})


@dataclass(frozen=True)
class Obligation:
    """One payment the debtor owes: an act, invoice or installment with its own due date."""

    id: str
    amount: Decimal
    due_date: date


@dataclass(frozen=True)
class Payment:
    """Money received. ``obligation_id=None`` means: apply to the oldest debt first."""

    date: date
    amount: Decimal
    obligation_id: str | None = None


@dataclass(frozen=True)
class Acknowledgement:
    """Debtor acknowledged the debt on this date (interrupts the limitation period)."""

    date: date
    obligation_id: str | None = None  # None: acknowledges all obligations


@dataclass(frozen=True)
class PenaltyTerms:
    rate_percent_per_day: Decimal
    base: str = "overdue_amount"
    cap_percent: Decimal | None = None
    cap_scope: CapScope = "per_obligation"
    # False: the day a payment arrives is not penalized. True: it still is.
    payment_day_accrues: bool = False


@dataclass(frozen=True)
class CalcWarning:
    code: str
    message: str


@dataclass(frozen=True)
class PenaltySegment:
    start: date
    end: date
    days: int
    balance: Decimal
    amount: Decimal
    formula: str


@dataclass(frozen=True)
class ObligationPenalty:
    obligation_id: str
    segments: tuple[PenaltySegment, ...]
    uncapped: Decimal
    cap_amount: Decimal | None
    amount: Decimal
    cap_applied: bool


@dataclass(frozen=True)
class PenaltyResult:
    total: Decimal
    uncapped_total: Decimal
    cap_applied: bool
    by_obligation: tuple[ObligationPenalty, ...]
    formula: str


@dataclass(frozen=True)
class LimitationResult:
    obligation_id: str
    status: LimitationStatus
    start_trigger: date
    deadline: date | None
    remaining_days: int | None
    interrupted_on: tuple[date, ...] = ()


@dataclass(frozen=True)
class DutyResult:
    amount: Decimal
    rate_percent: Decimal
    claim_amount: Decimal
    formula: str


@dataclass(frozen=True)
class CalcInput:
    as_of: date
    obligations: tuple[Obligation, ...]
    payments: tuple[Payment, ...] = ()
    penalty_terms: PenaltyTerms | None = None
    acknowledgements: tuple[Acknowledgement, ...] = ()
    plaintiff: Plaintiff = "legal_entity"
    procedure: Procedure = "claim"


@dataclass(frozen=True)
class CalcResult:
    as_of: date
    principal_total: Decimal
    paid_total: Decimal
    principal_outstanding: Decimal
    overpayment: Decimal
    penalty: PenaltyResult | None
    claim_amount: Decimal
    duty: DutyResult
    limitation: tuple[LimitationResult, ...]
    earliest_limitation: LimitationResult | None
    warnings: tuple[CalcWarning, ...] = field(default_factory=tuple)
    formulas: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Plain JSON-serializable structure: Decimals as strings, dates as ISO."""
        plain: dict[str, Any] = _plain(self)
        return plain


def _plain(value: Any) -> Any:
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, tuple | list):
        return [_plain(v) for v in value]
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if hasattr(value, "__dataclass_fields__"):
        return {name: _plain(getattr(value, name)) for name in value.__dataclass_fields__}
    return value
