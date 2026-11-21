"""Single entry point: one CalcInput in, one fully explained CalcResult out."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from lfai_calc.duty import calculate_duty
from lfai_calc.limitation import limitation_for
from lfai_calc.models import CalcInput, CalcResult, CalcWarning
from lfai_calc.money import fmt_date, fmt_money
from lfai_calc.params import DUTY_COURT_ORDER_SHARE, DUTY_ROUNDING
from lfai_calc.penalty import _validate, allocate_payments, calculate_penalty


def due_date_from(document_date: date, payment_days: int) -> date:
    """Due date for 'pay within N calendar days of the document date'.

    Calendar days only. Business-day terms are intentionally unsupported: they depend on
    the production calendar and must be resolved by a lawyer.
    """
    if payment_days < 0:
        raise ValueError("payment_days cannot be negative")
    return document_date + timedelta(days=payment_days)


def calculate(data: CalcInput) -> CalcResult:
    _validate(data.obligations, data.payments)
    warnings: list[CalcWarning] = []

    usable = tuple(p for p in data.payments if p.date <= data.as_of)
    if len(usable) != len(data.payments):
        warnings.append(
            CalcWarning(
                "payment_after_calculation_date",
                "Платежи с датой позже даты расчёта не учтены.",
            )
        )

    allocation, overpayment = allocate_payments(data.obligations, usable)
    principal_total = sum((o.amount for o in data.obligations), Decimal("0"))
    paid_total = sum((a for rows in allocation.values() for _, a in rows), Decimal("0"))
    principal_outstanding = principal_total - paid_total
    if overpayment > 0:
        warnings.append(
            CalcWarning("overpayment", f"Оплачено больше долга на {fmt_money(overpayment)} ₸.")
        )

    penalty = (
        calculate_penalty(data.obligations, allocation, data.penalty_terms, data.as_of)
        if data.penalty_terms is not None
        else None
    )
    penalty_total = penalty.total if penalty else Decimal("0")
    claim_amount = principal_outstanding + penalty_total
    duty = calculate_duty(claim_amount, data.plaintiff, data.procedure)

    outstanding_by_id = {
        o.id: o.amount - sum((a for _, a in allocation.get(o.id, [])), Decimal("0"))
        for o in data.obligations
    }
    limitation = tuple(
        limitation_for(o, outstanding_by_id[o.id], data.acknowledgements, data.as_of)
        for o in sorted(data.obligations, key=lambda o: (o.due_date, o.id))
    )
    open_items = [item for item in limitation if item.deadline is not None]
    earliest = min(open_items, key=lambda item: item.deadline or date.max) if open_items else None
    for item in limitation:
        if item.status == "expired":
            warnings.append(
                CalcWarning(
                    "limitation_expired",
                    f"По обязательству {item.obligation_id} срок исковой давности истёк "
                    f"{fmt_date(item.deadline) if item.deadline else ''}; иск под риском отказа.",
                )
            )

    if not DUTY_ROUNDING.verified:
        warnings.append(CalcWarning("unverified_parameter", f"Госпошлина: {DUTY_ROUNDING.source}."))
    if data.procedure == "court_order" and not DUTY_COURT_ORDER_SHARE.verified:
        warnings.append(
            CalcWarning("unverified_parameter", f"Госпошлина: {DUTY_COURT_ORDER_SHARE.source}.")
        )

    formulas = {
        "principal": (
            f"{fmt_money(principal_total)} − {fmt_money(paid_total)} "
            f"= {fmt_money(principal_outstanding)}"
        ),
        "duty": duty.formula,
    }
    if penalty:
        formulas["penalty"] = penalty.formula

    return CalcResult(
        as_of=data.as_of,
        principal_total=principal_total,
        paid_total=paid_total,
        principal_outstanding=principal_outstanding,
        overpayment=overpayment,
        penalty=penalty,
        claim_amount=claim_amount,
        duty=duty,
        limitation=limitation,
        earliest_limitation=earliest,
        warnings=tuple(warnings),
        formulas=formulas,
    )
