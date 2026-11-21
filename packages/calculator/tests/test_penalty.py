"""Penalty: every expected number below was calculated by hand, not by the code under test."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal as Dec

import pytest

from lfai_calc import (
    CalcInput,
    CalculationError,
    Obligation,
    Payment,
    PenaltyTerms,
    UnsupportedTermsError,
    calculate,
)


def run(
    obligations: tuple[Obligation, ...],
    *,
    as_of: date,
    payments: tuple[Payment, ...] = (),
    terms: PenaltyTerms | None = None,
) -> object:
    return calculate(
        CalcInput(as_of=as_of, obligations=obligations, payments=payments, penalty_terms=terms)
    )


def ob(oid: str, amount: str, due: date) -> Obligation:
    return Obligation(oid, Dec(amount), due)


RATE_01 = PenaltyTerms(Dec("0.1"))


def test_simple_penalty_thirty_days() -> None:
    r = calculate(
        CalcInput(
            as_of=date(2026, 10, 31),
            obligations=(ob("A1", "1000000", date(2026, 10, 1)),),
            penalty_terms=RATE_01,
        )
    )
    assert r.penalty is not None
    assert r.penalty.total == Dec("30000.00")  # 1 000 000 × 0.1 % × 30 days
    assert r.principal_outstanding == Dec("1000000")
    assert r.claim_amount == Dec("1030000.00")


def test_no_penalty_on_the_due_date_itself_and_one_day_after() -> None:
    day = date(2026, 10, 1)
    zero = calculate(
        CalcInput(as_of=day, obligations=(ob("A", "1000", day),), penalty_terms=RATE_01)
    )
    one = calculate(
        CalcInput(
            as_of=day + timedelta(days=1),
            obligations=(ob("A", "1000", day),),
            penalty_terms=RATE_01,
        )
    )
    assert zero.penalty is not None and zero.penalty.total == Dec("0")
    assert one.penalty is not None and one.penalty.total == Dec("1.00")  # 1 000 × 0.1 % × 1


def test_leap_year_day_count() -> None:
    r = calculate(
        CalcInput(
            as_of=date(2028, 3, 1),
            obligations=(ob("A", "1000", date(2028, 2, 27)),),
            penalty_terms=RATE_01,
        )
    )
    assert r.penalty is not None
    assert r.penalty.by_obligation[0].segments[0].days == 3  # 28 Feb, 29 Feb, 1 Mar
    assert r.penalty.total == Dec("3.00")


def test_cap_is_applied_per_obligation() -> None:
    r = calculate(
        CalcInput(
            as_of=date(2026, 10, 31),
            obligations=(ob("A", "100000", date(2026, 10, 1)),),
            penalty_terms=PenaltyTerms(Dec("1"), cap_percent=Dec("10")),
        )
    )
    assert r.penalty is not None
    assert r.penalty.uncapped_total == Dec("30000.00")  # 100 000 × 1 % × 30
    assert r.penalty.total == Dec("10000.00")  # capped at 10 % of 100 000
    assert r.penalty.cap_applied is True


def test_penalty_exactly_at_cap_is_not_flagged_as_capped() -> None:
    r = calculate(
        CalcInput(
            as_of=date(2026, 10, 31),
            obligations=(ob("A", "100000", date(2026, 10, 1)),),
            penalty_terms=PenaltyTerms(Dec("1"), cap_percent=Dec("30")),
        )
    )
    assert r.penalty is not None
    assert r.penalty.total == Dec("30000.00")
    assert r.penalty.cap_applied is False


def test_total_principal_cap_scope() -> None:
    r = calculate(
        CalcInput(
            as_of=date(2026, 10, 11),
            obligations=(
                ob("A", "100000", date(2026, 10, 1)),
                ob("B", "100000", date(2026, 10, 1)),
            ),
            penalty_terms=PenaltyTerms(Dec("1"), cap_percent=Dec("5"), cap_scope="total_principal"),
        )
    )
    assert r.penalty is not None
    assert r.penalty.uncapped_total == Dec("20000.00")  # 2 × (100 000 × 1 % × 10)
    assert r.penalty.total == Dec("10000.00")  # 5 % of 200 000
    assert r.penalty.cap_applied is True


def test_partial_payment_splits_the_accrual_period() -> None:
    r = calculate(
        CalcInput(
            as_of=date(2026, 10, 31),
            obligations=(ob("A", "1000000", date(2026, 10, 1)),),
            payments=(Payment(date(2026, 10, 11), Dec("400000")),),
            penalty_terms=RATE_01,
        )
    )
    assert r.penalty is not None
    # 2–10 Oct: 9 days × 1 000 = 9 000; 11–31 Oct: 21 days × 600 = 12 600
    assert r.penalty.total == Dec("21600.00")
    assert r.principal_outstanding == Dec("600000")
    assert [s.days for s in r.penalty.by_obligation[0].segments] == [9, 21]


def test_payment_day_can_be_configured_to_accrue() -> None:
    r = calculate(
        CalcInput(
            as_of=date(2026, 10, 31),
            obligations=(ob("A", "1000000", date(2026, 10, 1)),),
            payments=(Payment(date(2026, 10, 11), Dec("400000")),),
            penalty_terms=PenaltyTerms(Dec("0.1"), payment_day_accrues=True),
        )
    )
    assert r.penalty is not None
    # 2–11 Oct: 10 days × 1 000 = 10 000; 12–31 Oct: 20 days × 600 = 12 000
    assert r.penalty.total == Dec("22000.00")


def test_prepayment_reduces_balance_from_the_first_overdue_day() -> None:
    r = calculate(
        CalcInput(
            as_of=date(2026, 10, 11),
            obligations=(ob("A", "100000", date(2026, 10, 1)),),
            payments=(Payment(date(2026, 9, 20), Dec("40000")),),
            penalty_terms=PenaltyTerms(Dec("1")),
        )
    )
    assert r.penalty is not None
    assert r.penalty.total == Dec("6000.00")  # 60 000 × 1 % × 10


def test_full_payment_stops_accrual_and_clears_principal() -> None:
    r = calculate(
        CalcInput(
            as_of=date(2026, 11, 21),
            obligations=(ob("A", "100000", date(2026, 10, 1)),),
            payments=(Payment(date(2026, 10, 11), Dec("100000")),),
            penalty_terms=PenaltyTerms(Dec("1")),
        )
    )
    assert r.penalty is not None
    assert r.penalty.total == Dec("9000.00")  # 2–10 Oct: 9 days × 1 000; the payment day is free
    assert r.principal_outstanding == Dec("0")


def test_unspecified_payment_goes_to_the_oldest_obligation_first() -> None:
    r = calculate(
        CalcInput(
            as_of=date(2026, 3, 31),
            obligations=(
                ob("A2", "200000", date(2026, 2, 10)),
                ob("A1", "100000", date(2026, 1, 10)),
            ),
            payments=(Payment(date(2026, 3, 1), Dec("150000")),),
            penalty_terms=RATE_01,
        )
    )
    assert r.penalty is not None
    by_id = {p.obligation_id: p.amount for p in r.penalty.by_obligation}
    assert by_id["A1"] == Dec("4900.00")  # 11 Jan–28 Feb: 49 days × 100
    # A2: 11–28 Feb 18 days × 200 = 3 600; 1–31 Mar 31 days × 150 = 4 650
    assert by_id["A2"] == Dec("8250.00")
    assert r.penalty.total == Dec("13150.00")
    assert r.principal_outstanding == Dec("150000")


def test_explicit_payment_target_is_respected() -> None:
    r = calculate(
        CalcInput(
            as_of=date(2026, 3, 1),
            obligations=(
                ob("A1", "100000", date(2026, 1, 10)),
                ob("A2", "100000", date(2026, 2, 10)),
            ),
            payments=(Payment(date(2026, 3, 1), Dec("100000"), obligation_id="A2"),),
            penalty_terms=RATE_01,
        )
    )
    assert r.penalty is not None
    by_id = {p.obligation_id: p.amount for p in r.penalty.by_obligation}
    assert by_id["A1"] == Dec("5000.00")  # 11 Jan–1 Mar: 50 days × 100
    assert by_id["A2"] == Dec("1800.00")  # 11–28 Feb: 18 days × 100, payment day free
    assert r.principal_outstanding == Dec("100000")


def test_overpayment_is_reported_not_silently_lost() -> None:
    r = calculate(
        CalcInput(
            as_of=date(2026, 11, 1),
            obligations=(ob("A", "100000", date(2026, 10, 1)),),
            payments=(Payment(date(2026, 10, 5), Dec("120000")),),
        )
    )
    assert r.overpayment == Dec("20000")
    assert r.principal_outstanding == Dec("0")
    assert any(w.code == "overpayment" for w in r.warnings)


def test_payment_dated_after_calculation_date_is_ignored_with_warning() -> None:
    r = calculate(
        CalcInput(
            as_of=date(2026, 10, 15),
            obligations=(ob("A", "100000", date(2026, 10, 1)),),
            payments=(Payment(date(2026, 10, 20), Dec("100000")),),
        )
    )
    assert r.principal_outstanding == Dec("100000")
    assert any(w.code == "payment_after_calculation_date" for w in r.warnings)


def test_segment_rounding_is_half_up_and_total_is_sum_of_rounded_segments() -> None:
    r = calculate(
        CalcInput(
            as_of=date(2026, 10, 4),
            obligations=(ob("A", "33333.33", date(2026, 10, 1)),),
            penalty_terms=PenaltyTerms(Dec("0.03")),
        )
    )
    assert r.penalty is not None
    # 33 333.33 × 0.03 % × 3 = 30.0000 → 30.00
    assert r.penalty.total == Dec("30.00")
    r2 = calculate(
        CalcInput(
            as_of=date(2026, 10, 2),
            obligations=(ob("A", "1666.67", date(2026, 10, 1)),),
            penalty_terms=PenaltyTerms(Dec("0.03")),
        )
    )
    assert r2.penalty is not None
    assert r2.penalty.total == Dec("0.50")  # 0.500001 rounds to 0.50


@pytest.mark.parametrize("base", ["contract_total", "other"])
def test_unsupported_penalty_base_is_refused(base: str) -> None:
    with pytest.raises(UnsupportedTermsError):
        calculate(
            CalcInput(
                as_of=date(2026, 10, 31),
                obligations=(ob("A", "1000", date(2026, 10, 1)),),
                penalty_terms=PenaltyTerms(Dec("0.1"), base=base),
            )
        )


def test_invalid_inputs_are_refused() -> None:
    day = date(2026, 10, 1)
    with pytest.raises(CalculationError):
        calculate(CalcInput(as_of=day, obligations=(ob("A", "-5", day),)))
    with pytest.raises(CalculationError):
        calculate(CalcInput(as_of=day, obligations=(ob("A", "5", day), ob("A", "6", day))))
    with pytest.raises(CalculationError):
        calculate(
            CalcInput(
                as_of=day,
                obligations=(ob("A", "5", day),),
                payments=(Payment(day, Dec("1"), obligation_id="NOPE"),),
            )
        )
    with pytest.raises(CalculationError):
        calculate(
            CalcInput(
                as_of=day, obligations=(ob("A", "5", day),), penalty_terms=PenaltyTerms(Dec("101"))
            )
        )


def test_penalty_never_decreases_over_time_and_payments_never_increase_it() -> None:
    due = date(2026, 1, 1)
    obligations = (ob("A", "250000.55", due), ob("B", "99999.99", due + timedelta(days=20)))
    terms = PenaltyTerms(Dec("0.07"), cap_percent=Dec("50"))
    previous = Dec("0")
    for offset in range(0, 400, 7):
        as_of = due + timedelta(days=offset)
        plain = calculate(CalcInput(as_of=as_of, obligations=obligations, penalty_terms=terms))
        paid = calculate(
            CalcInput(
                as_of=as_of,
                obligations=obligations,
                payments=(Payment(due + timedelta(days=30), Dec("50000")),),
                penalty_terms=terms,
            )
        )
        assert plain.penalty is not None and paid.penalty is not None
        assert plain.penalty.total >= previous
        assert paid.penalty.total <= plain.penalty.total
        seg_sum = sum((s.amount for p in plain.penalty.by_obligation for s in p.segments), Dec("0"))
        assert seg_sum == plain.penalty.uncapped_total
        previous = plain.penalty.total
