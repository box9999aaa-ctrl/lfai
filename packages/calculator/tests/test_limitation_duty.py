"""Limitation period and state duty."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal as Dec

import pytest

from lfai_calc import (
    Acknowledgement,
    CalcInput,
    Obligation,
    Payment,
    PenaltyTerms,
    calculate,
    due_date_from,
)
from lfai_calc.money import to_decimal

AS_OF = date(2026, 11, 21)


def one(due: date, **kw: object) -> object:
    return calculate(
        CalcInput(as_of=AS_OF, obligations=(Obligation("A", Dec("1000"), due),), **kw)  # type: ignore[arg-type]
    )


def test_three_year_deadline_and_remaining_days() -> None:
    r = one(date(2026, 1, 10))
    item = r.limitation[0]
    assert item.deadline == date(2029, 1, 10)
    assert item.remaining_days == 781  # 21 Nov 2026 → 10 Jan 2029, 2028 is a leap year
    assert item.status == "ok"


def test_29_february_due_date_falls_back_to_28_february() -> None:
    r = one(date(2024, 2, 29))
    assert r.limitation[0].deadline == date(2027, 2, 28)


def test_critical_boundary_is_ninety_days() -> None:
    assert one(date(2024, 2, 19)).limitation[0].remaining_days == 90
    assert one(date(2024, 2, 19)).limitation[0].status == "critical"
    assert one(date(2024, 2, 20)).limitation[0].remaining_days == 91
    assert one(date(2024, 2, 20)).limitation[0].status == "ok"


def test_last_day_is_still_inside_the_period_and_next_day_is_expired() -> None:
    today = one(date(2023, 11, 21)).limitation[0]
    assert today.remaining_days == 0 and today.status == "critical"
    gone = one(date(2023, 11, 20))
    assert gone.limitation[0].status == "expired"
    assert any(w.code == "limitation_expired" for w in gone.warnings)


def test_acknowledgement_restarts_the_period() -> None:
    r = one(date(2022, 3, 1), acknowledgements=(Acknowledgement(date(2024, 12, 1)),))
    item = r.limitation[0]
    assert item.deadline == date(2027, 12, 1)
    assert item.interrupted_on == (date(2024, 12, 1),)
    assert item.status == "ok"


def test_chained_acknowledgements() -> None:
    r = one(
        date(2020, 1, 1),
        acknowledgements=(Acknowledgement(date(2022, 12, 31)), Acknowledgement(date(2025, 12, 30))),
    )
    assert r.limitation[0].deadline == date(2028, 12, 30)


def test_acknowledgement_after_expiry_does_not_revive_the_claim() -> None:
    r = one(date(2020, 1, 10), acknowledgements=(Acknowledgement(date(2023, 6, 1)),))
    assert r.limitation[0].deadline == date(2023, 1, 10)
    assert r.limitation[0].status == "expired"
    assert r.limitation[0].interrupted_on == ()


def test_acknowledgement_can_target_a_single_obligation() -> None:
    r = calculate(
        CalcInput(
            as_of=AS_OF,
            obligations=(
                Obligation("A1", Dec("100"), date(2024, 1, 10)),
                Obligation("A2", Dec("100"), date(2024, 1, 10)),
            ),
            acknowledgements=(Acknowledgement(date(2025, 6, 1), obligation_id="A1"),),
        )
    )
    by_id = {x.obligation_id: x for x in r.limitation}
    assert by_id["A1"].deadline == date(2028, 6, 1)
    assert by_id["A2"].deadline == date(2027, 1, 10)
    assert r.earliest_limitation is by_id["A2"]


def test_paid_obligation_has_no_limitation_deadline() -> None:
    r = one(date(2024, 1, 10), payments=(Payment(date(2024, 2, 1), Dec("1000")),))
    assert r.limitation[0].status == "paid"
    assert r.limitation[0].deadline is None
    assert r.earliest_limitation is None


@pytest.mark.parametrize(
    ("plaintiff", "procedure", "claim", "expected"),
    [
        ("legal_entity", "claim", "1000000", "30000"),
        ("individual", "claim", "1000000", "10000"),
        ("legal_entity", "court_order", "1000000", "15000"),
        ("legal_entity", "claim", "50", "2"),  # 1.5 rounds half up
        ("legal_entity", "claim", "16.00", "0"),  # 0.48 → 0
    ],
)
def test_state_duty(plaintiff: str, procedure: str, claim: str, expected: str) -> None:
    r = calculate(
        CalcInput(
            as_of=AS_OF,
            obligations=(Obligation("A", Dec(claim), date(2026, 11, 21)),),
            plaintiff=plaintiff,  # type: ignore[arg-type]
            procedure=procedure,  # type: ignore[arg-type]
        )
    )
    assert r.duty.amount == Dec(expected)


def test_duty_is_charged_on_principal_plus_penalty() -> None:
    r = calculate(
        CalcInput(
            as_of=date(2026, 11, 21),
            obligations=(Obligation("A1", Dec("3000000"), date(2026, 9, 1)),),
            payments=(Payment(date(2026, 10, 1), Dec("1000000")),),
            penalty_terms=PenaltyTerms(Dec("0.1"), cap_percent=Dec("10")),
        )
    )
    assert r.penalty is not None
    # 3 000 000 × 0.1 % × 29 = 87 000; 2 000 000 × 0.1 % × 52 = 104 000
    assert r.penalty.total == Dec("191000.00")
    assert r.claim_amount == Dec("2191000.00")
    assert r.duty.amount == Dec("65730")  # 3 % of 2 191 000
    assert r.formulas["principal"] == "3 000 000,00 − 1 000 000,00 = 2 000 000,00"


def test_unverified_parameters_surface_as_warnings() -> None:
    r = one(date(2026, 1, 10), procedure="court_order")
    messages = [w.message for w in r.warnings if w.code == "unverified_parameter"]
    assert any("50 %" in m for m in messages)


def test_result_is_json_serializable_and_uses_strings_for_money() -> None:
    r = one(date(2026, 1, 10), penalty_terms=PenaltyTerms(Dec("0.1")))
    payload = r.to_dict()
    text = json.dumps(payload, ensure_ascii=False)
    assert isinstance(payload["claim_amount"], str)
    assert "2026-11-21" in text


def test_floats_are_rejected() -> None:
    with pytest.raises(TypeError):
        to_decimal(0.1)  # type: ignore[arg-type]
    assert to_decimal("0.1") + to_decimal("0.2") == Dec("0.3")


def test_due_date_from_calendar_days() -> None:
    assert due_date_from(date(2026, 1, 25), 10) == date(2026, 2, 4)
    assert due_date_from(date(2026, 1, 25), 0) == date(2026, 1, 25)
    with pytest.raises(ValueError):
        due_date_from(date(2026, 1, 25), -1)
