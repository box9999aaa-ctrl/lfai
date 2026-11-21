"""Contractual penalty (пеня) calculation.

Conventions, all deliberate and covered by tests:

* Penalty accrues for each calendar day after the due date up to and including the
  calculation date.
* A payment received on day p stops accrual from day p (the day of payment is not
  penalized) unless ``payment_day_accrues`` is set.
* Payments without an explicit target go to the oldest obligation first.
* Each segment is rounded half-up to 0.01; the obligation total is the sum of rounded
  segments; the cap is applied to that sum.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from lfai_calc.errors import CalculationError, UnsupportedTermsError
from lfai_calc.models import (
    SUPPORTED_PENALTY_BASES,
    Obligation,
    ObligationPenalty,
    Payment,
    PenaltyResult,
    PenaltySegment,
    PenaltyTerms,
)
from lfai_calc.money import HUNDRED, fmt_date, fmt_money, fmt_percent, round_cents

Allocation = dict[str, list[tuple[date, Decimal]]]


def allocate_payments(
    obligations: tuple[Obligation, ...], payments: tuple[Payment, ...]
) -> tuple[Allocation, Decimal]:
    """Distribute payments over obligations. Returns (allocation, overpayment)."""
    remaining = {o.id: o.amount for o in obligations}
    applied: Allocation = defaultdict(list)
    order = sorted(obligations, key=lambda o: (o.due_date, o.id))
    overpayment = Decimal("0")

    for payment in sorted(payments, key=lambda p: p.date):
        left = payment.amount
        if payment.obligation_id is not None:
            if payment.obligation_id not in remaining:
                raise CalculationError(
                    f"payment refers to unknown obligation {payment.obligation_id}"
                )
            take = min(left, remaining[payment.obligation_id])
            if take > 0:
                applied[payment.obligation_id].append((payment.date, take))
                remaining[payment.obligation_id] -= take
                left -= take
        for obligation in order:
            if left <= 0:
                break
            take = min(left, remaining[obligation.id])
            if take > 0:
                applied[obligation.id].append((payment.date, take))
                remaining[obligation.id] -= take
                left -= take
        overpayment += left
    return dict(applied), overpayment


def _validate(obligations: tuple[Obligation, ...], payments: tuple[Payment, ...]) -> None:
    seen: set[str] = set()
    for o in obligations:
        if o.amount <= 0:
            raise CalculationError(f"obligation {o.id}: amount must be positive")
        if o.id in seen:
            raise CalculationError(f"duplicate obligation id {o.id}")
        seen.add(o.id)
    for p in payments:
        if p.amount <= 0:
            raise CalculationError("payment amount must be positive")


def _validate_terms(terms: PenaltyTerms) -> None:
    if terms.base not in SUPPORTED_PENALTY_BASES:
        raise UnsupportedTermsError(
            f"penalty base {terms.base!r} is not supported by the calculator; "
            "a lawyer must calculate it manually"
        )
    if terms.rate_percent_per_day < 0 or terms.rate_percent_per_day > HUNDRED:
        raise CalculationError("penalty rate must be between 0 and 100 percent per day")
    if terms.cap_percent is not None and terms.cap_percent <= 0:
        raise CalculationError("cap percent must be positive when given")


def calculate_penalty(
    obligations: tuple[Obligation, ...],
    allocation: Allocation,
    terms: PenaltyTerms,
    as_of: date,
) -> PenaltyResult:
    _validate_terms(terms)
    rate = terms.rate_percent_per_day
    results: list[ObligationPenalty] = []

    for obligation in sorted(obligations, key=lambda o: (o.due_date, o.id)):
        first = obligation.due_date + timedelta(days=1)
        change_days: list[tuple[date, Decimal]] = []
        for pay_date, amount in allocation.get(obligation.id, []):
            effective = pay_date + timedelta(days=1) if terms.payment_day_accrues else pay_date
            change_days.append((effective, amount))
        change_days.sort()

        balance = obligation.amount
        for effective, amount in change_days:
            if effective <= first:
                balance -= amount
        future = [(d, a) for d, a in change_days if first < d <= as_of]

        segments: list[PenaltySegment] = []
        if first <= as_of:
            seg_start = first
            boundaries: dict[date, Decimal] = defaultdict(lambda: Decimal("0"))
            for d, a in future:
                boundaries[d] += a
            for boundary in sorted(boundaries):
                segments.extend(_segment(seg_start, boundary - timedelta(days=1), balance, rate))
                balance -= boundaries[boundary]
                seg_start = boundary
            segments.extend(_segment(seg_start, as_of, balance, rate))

        uncapped = sum((s.amount for s in segments), Decimal("0"))
        cap_amount: Decimal | None = None
        amount = uncapped
        cap_applied = False
        if terms.cap_percent is not None and terms.cap_scope == "per_obligation":
            cap_amount = round_cents(obligation.amount * terms.cap_percent / HUNDRED)
            if uncapped > cap_amount:
                amount, cap_applied = cap_amount, True
        results.append(
            ObligationPenalty(
                obligation_id=obligation.id,
                segments=tuple(segments),
                uncapped=uncapped,
                cap_amount=cap_amount,
                amount=amount,
                cap_applied=cap_applied,
            )
        )

    uncapped_total = sum((r.uncapped for r in results), Decimal("0"))
    total = sum((r.amount for r in results), Decimal("0"))
    cap_applied_any = any(r.cap_applied for r in results)
    formula_cap = ""
    if terms.cap_percent is not None and terms.cap_scope == "total_principal":
        cap_total = round_cents(
            sum((o.amount for o in obligations), Decimal("0")) * terms.cap_percent / HUNDRED
        )
        if total > cap_total:
            total, cap_applied_any = cap_total, True
            formula_cap = (
                f"; ограничено потолком {fmt_percent(terms.cap_percent)} "
                f"от суммы долга = {fmt_money(cap_total)}"
            )
    elif cap_applied_any:
        cap_text = fmt_percent(terms.cap_percent or Decimal("0"))
        formula_cap = f"; потолок {cap_text} применён к отдельным обязательствам"

    formula = (
        f"Пеня {fmt_percent(rate)} в день на сумму просрочки, по {fmt_date(as_of)} включительно: "
        f"{fmt_money(uncapped_total)} → {fmt_money(total)}{formula_cap}"
    )
    return PenaltyResult(
        total=total,
        uncapped_total=uncapped_total,
        cap_applied=cap_applied_any,
        by_obligation=tuple(results),
        formula=formula,
    )


def _segment(start: date, end: date, balance: Decimal, rate: Decimal) -> list[PenaltySegment]:
    days = (end - start).days + 1
    if days <= 0 or balance <= 0:
        return []
    amount = round_cents(balance * rate / HUNDRED * days)
    formula = (
        f"{fmt_money(balance)} × {fmt_percent(rate)} × {days} дн. "
        f"({fmt_date(start)}–{fmt_date(end)}) = {fmt_money(amount)}"
    )
    return [
        PenaltySegment(
            start=start, end=end, days=days, balance=balance, amount=amount, formula=formula
        )
    ]
