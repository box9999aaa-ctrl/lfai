"""Contract tests for CaseCard schema and state-machine gates."""

from __future__ import annotations

import subprocess
import sys
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from pydantic import ValidationError

from lfai_schema import (
    CASE_SCHEMA_VERSION,
    ActorRole,
    CalculatedValue,
    CalculationBlock,
    CaseCard,
    CaseStatus,
    ClientTimelineStage,
    ContractBlock,
    CriticNote,
    CriticSeverity,
    DebtAcknowledgement,
    DecisionAction,
    DecisionRecord,
    EscalationNote,
    ExtractedField,
    FieldSource,
    GateViolationError,
    InvalidTransitionError,
    PartiesBlock,
    PartyInfo,
    PenaltyBase,
    PenaltyClause,
    PrimaryDocument,
    PrimaryDocumentType,
    collect_low_confidence_fields,
    to_client_timeline_stage,
    transition_case_status,
)


def _src(fragment: str = "п. 4.2 договора", doc_id: str = "doc-1") -> FieldSource:
    return FieldSource(
        document_id=doc_id,
        file_name="contract_synthetic.pdf",
        page=1,
        fragment=fragment,
    )


def _sample_case(status: CaseStatus = CaseStatus.INTAKE) -> CaseCard:
    now = datetime(2026, 11, 20, 10, 0, tzinfo=UTC)
    return CaseCard(
        id=uuid4(),
        status=status,
        created_at=now,
        updated_at=now,
        parties=PartiesBlock(
            creditor=PartyInfo(
                name=ExtractedField[str](
                    value="ТОО «Альфа Поставка»", source=_src(), confidence=0.98
                ),
                bin=ExtractedField[str](value="123456789012", source=_src(), confidence=0.99),
                address=ExtractedField[str](
                    value="г. Алматы, ул. Тестовая, 10", source=_src(), confidence=0.95
                ),
                signatory=ExtractedField[str](
                    value="Иванов И.И.", source=_src(), confidence=0.94
                ),
                authority=ExtractedField[str](value="Устав", source=_src(), confidence=0.93),
            ),
            debtor=PartyInfo(
                name=ExtractedField[str](
                    value="ТОО «Бета Логистика»", source=_src(), confidence=0.97
                ),
                bin=ExtractedField[str](value="210987654321", source=_src(), confidence=0.99),
                address=ExtractedField[str](
                    value="г. Астана, пр. Тестовый, 5", source=_src(), confidence=0.92
                ),
                signatory=ExtractedField[str](
                    value="Петров П.П.", source=_src(), confidence=0.91
                ),
                authority=ExtractedField[str](
                    value="Приказ № 12", source=_src(), confidence=0.90
                ),
            ),
        ),
        contract=ContractBlock(
            number=ExtractedField[str](value="Д-2026/01", source=_src(), confidence=0.98),
            contract_date=ExtractedField[date](
                value=date(2026, 1, 15), source=_src(), confidence=0.97
            ),
            subject=ExtractedField[str](value="Поставка товара", source=_src(), confidence=0.95),
            payment_term=ExtractedField[str](
                value="10 рабочих дней с даты подписания АВР", source=_src(), confidence=0.91
            ),
            payment_due_date=ExtractedField[date](
                value=date(2026, 2, 10), source=_src(), confidence=0.90
            ),
            penalty_clause=PenaltyClause(
                rate_percent_per_day=ExtractedField[Decimal](
                    value=Decimal("0.1"), source=_src(), confidence=0.96
                ),
                base=ExtractedField[PenaltyBase](
                    value=PenaltyBase.OVERDUE_AMOUNT, source=_src(), confidence=0.95
                ),
                cap_percent=ExtractedField[Decimal](
                    value=Decimal("10.0"), source=_src(), confidence=0.94
                ),
                clause_reference=ExtractedField[str](
                    value="п. 6.2", source=_src(), confidence=0.96
                ),
            ),
        ),
        primary_documents=[
            PrimaryDocument(
                id=uuid4(),
                doc_type=PrimaryDocumentType.ACT,
                number=ExtractedField[str](value="АВР-44", source=_src("Акт 44"), confidence=0.97),
                doc_date=ExtractedField[date](
                    value=date(2026, 1, 27), source=_src("Акт 44"), confidence=0.96
                ),
                amount_kzt=ExtractedField[Decimal](
                    value=Decimal("1500000.00"), source=_src("Акт 44"), confidence=0.99
                ),
            )
        ],
        correspondence=[
            DebtAcknowledgement(
                id=uuid4(),
                acknowledged_date=ExtractedField[date](
                    value=date(2026, 4, 5), source=_src("Письмо"), confidence=0.90
                ),
                summary=ExtractedField[str](
                    value="Гарантийное письмо об оплате", source=_src("Письмо"), confidence=0.89
                ),
            )
        ],
        calculation=CalculationBlock(
            principal_kzt=CalculatedValue[Decimal](
                value=Decimal("1500000.00"),
                formula="sum(acts) - payments",
                source_refs=[_src("Акт 44")],
            ),
            penalty_kzt=CalculatedValue[Decimal](
                value=Decimal("150000.00"),
                formula="min(principal * 0.001 * overdue_days, principal * 0.10)",
                source_refs=[_src("п. 6.2")],
            ),
            state_duty_kzt=CalculatedValue[Decimal](
                value=Decimal("49500.00"),
                formula="0.03 * (principal + penalty)",
                source_refs=[],
            ),
            limitation_remaining_days=CalculatedValue[int](
                value=850,
                formula="3_years_from_due_or_ack - elapsed",
                source_refs=[_src("Письмо")],
            ),
            calculated_at=now,
        ),
        critic_notes=[
            CriticNote(
                id=uuid4(),
                severity=CriticSeverity.INFO,
                field_path="contract.number",
                message="Сверено с договором",
            )
        ],
        escalation_notes=[
            EscalationNote(
                id=uuid4(),
                reason="Тестовая отметка эскалации",
                field_path="parties.debtor.authority",
                created_at=now,
            )
        ],
    )


def test_case_card_round_trip() -> None:
    case = _sample_case()
    assert case.schema_version == CASE_SCHEMA_VERSION
    raw = case.model_dump_json()
    restored = CaseCard.model_validate_json(raw)
    assert restored == case


def test_bin_must_be_12_digits() -> None:
    with pytest.raises(ValidationError):
        PartyInfo(bin=ExtractedField[str](value="12345", source=_src(), confidence=0.9))


def test_low_confidence_detection() -> None:
    case = _sample_case()
    case.parties.debtor.authority.confidence = 0.42
    flagged = collect_low_confidence_fields(case, threshold=0.85)
    assert "parties.debtor.authority" in flagged


def test_client_timeline_mapping_covers_all_statuses() -> None:
    for status in CaseStatus:
        stage = to_client_timeline_stage(status)
        assert isinstance(stage, ClientTimelineStage)


def test_mandatory_gates_cannot_be_bypassed() -> None:
    case = _sample_case(status=CaseStatus.AWAITING_LAWYER_SIGNATURE)
    now = datetime(2026, 11, 20, 11, 0, tzinfo=UTC)

    # Attempting to jump straight to READY_TO_SEND or SENT fails with GateViolationError
    with pytest.raises(GateViolationError):
        transition_case_status(
            case,
            CaseStatus.READY_TO_SEND,
            DecisionRecord(
                id=uuid4(),
                actor_id="system",
                actor_role=ActorRole.SYSTEM,
                action=DecisionAction.ADVANCE,
                from_status=CaseStatus.AWAITING_LAWYER_SIGNATURE,
                to_status=CaseStatus.READY_TO_SEND,
                decided_at=now,
            ),
        )

    with pytest.raises(GateViolationError):
        transition_case_status(
            case,
            CaseStatus.SENT,
            DecisionRecord(
                id=uuid4(),
                actor_id="system",
                actor_role=ActorRole.SYSTEM,
                action=DecisionAction.SEND,
                from_status=CaseStatus.AWAITING_LAWYER_SIGNATURE,
                to_status=CaseStatus.SENT,
                decided_at=now,
            ),
        )


def test_mandatory_gates_succeed_in_order_and_reset_on_revision() -> None:
    case = _sample_case(status=CaseStatus.AWAITING_LAWYER_SIGNATURE)
    t1 = datetime(2026, 11, 20, 11, 0, tzinfo=UTC)
    t2 = datetime(2026, 11, 20, 11, 5, tzinfo=UTC)
    t3 = datetime(2026, 11, 20, 11, 10, tzinfo=UTC)

    # Gate 1: Lawyer signs
    case = transition_case_status(
        case,
        CaseStatus.AWAITING_CLIENT_APPROVAL,
        DecisionRecord(
            id=uuid4(),
            actor_id="lawyer-1",
            actor_role=ActorRole.LAWYER,
            action=DecisionAction.APPROVE_LAWYER_SIGNATURE,
            from_status=CaseStatus.AWAITING_LAWYER_SIGNATURE,
            to_status=CaseStatus.AWAITING_CLIENT_APPROVAL,
            decided_at=t1,
        ),
    )

    # Client requests revision -> invalidates previous lawyer signature
    case = transition_case_status(
        case,
        CaseStatus.DRAFTING,
        DecisionRecord(
            id=uuid4(),
            actor_id="client-1",
            actor_role=ActorRole.CLIENT,
            action=DecisionAction.REQUEST_REVISION,
            from_status=CaseStatus.AWAITING_CLIENT_APPROVAL,
            to_status=CaseStatus.DRAFTING,
            comment="Уточнить номер акта",
            decided_at=t2,
        ),
    )

    # Cannot jump back to client approval without new lawyer signature
    with pytest.raises(InvalidTransitionError):
        transition_case_status(
            case,
            CaseStatus.AWAITING_CLIENT_APPROVAL,
            DecisionRecord(
                id=uuid4(),
                actor_id="client-1",
                actor_role=ActorRole.CLIENT,
                action=DecisionAction.APPROVE_CLIENT,
                from_status=CaseStatus.DRAFTING,
                to_status=CaseStatus.AWAITING_CLIENT_APPROVAL,
                decided_at=t3,
            ),
        )

    # Complete cycle through both mandatory human gates
    for target, actor_role, action in [
        (CaseStatus.CRITIQUING, ActorRole.SYSTEM, DecisionAction.ADVANCE),
        (CaseStatus.AWAITING_LAWYER_SIGNATURE, ActorRole.SYSTEM, DecisionAction.ADVANCE),
        (
            CaseStatus.AWAITING_CLIENT_APPROVAL,
            ActorRole.LAWYER,
            DecisionAction.APPROVE_LAWYER_SIGNATURE,
        ),
        (CaseStatus.READY_TO_SEND, ActorRole.CLIENT, DecisionAction.APPROVE_CLIENT),
        (CaseStatus.SENT, ActorRole.LAWYER, DecisionAction.SEND),
    ]:
        case = transition_case_status(
            case,
            target,
            DecisionRecord(
                id=uuid4(),
                actor_id=f"{actor_role.value}-1",
                actor_role=actor_role,
                action=action,
                from_status=case.status,
                to_status=target,
                decided_at=t3,
            ),
        )
    assert case.status == CaseStatus.SENT


def test_generated_schema_is_in_sync() -> None:
    script = Path(__file__).resolve().parent.parent / "scripts" / "export_schema.py"
    result = subprocess.run(
        [sys.executable, str(script), "--check"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr + result.stdout
