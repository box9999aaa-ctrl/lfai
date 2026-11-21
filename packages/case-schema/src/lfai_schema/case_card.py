"""Canonical Pydantic v2 schema for the CaseCard contract."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

CASE_SCHEMA_VERSION = "0.1.0"
DEFAULT_CONFIDENCE_THRESHOLD = 0.85

BINStr = Annotated[str, Field(pattern=r"^\d{12}$", description="12-digit Kazakhstan BIN")]
MoneyDecimal = Annotated[Decimal, Field(ge=Decimal("0.00"), decimal_places=2)]


class StrictModel(BaseModel):
    """Base contract model forbidding unknown fields."""

    model_config = ConfigDict(extra="forbid")


class CaseStatus(StrEnum):
    """Internal case workflow states including mandatory human-in-the-loop gates."""

    INTAKE = "intake"
    QUALIFYING = "qualifying"
    EXTRACTING = "extracting"
    CALCULATING = "calculating"
    DRAFTING = "drafting"
    CRITIQUING = "critiquing"
    AWAITING_LAWYER_SIGNATURE = "awaiting_lawyer_signature"
    AWAITING_CLIENT_APPROVAL = "awaiting_client_approval"
    READY_TO_SEND = "ready_to_send"
    SENT = "sent"
    DEBTOR_REPLIED = "debtor_replied"
    ESCALATED = "escalated"
    CLOSED = "closed"


class ClientTimelineStage(StrEnum):
    """Five client-facing timeline stages from AGENTS.md section 7."""

    ACCEPTED = "accepted"
    VERIFIED = "verified"
    AWAITING_YOUR_APPROVAL = "awaiting_your_approval"
    SENT = "sent"
    DEBTOR_REPLIED = "debtor_replied"


CASE_STATUS_TO_CLIENT_STAGE: dict[CaseStatus, ClientTimelineStage] = {
    CaseStatus.INTAKE: ClientTimelineStage.ACCEPTED,
    CaseStatus.QUALIFYING: ClientTimelineStage.ACCEPTED,
    CaseStatus.EXTRACTING: ClientTimelineStage.ACCEPTED,
    CaseStatus.CALCULATING: ClientTimelineStage.ACCEPTED,
    CaseStatus.DRAFTING: ClientTimelineStage.ACCEPTED,
    CaseStatus.CRITIQUING: ClientTimelineStage.VERIFIED,
    CaseStatus.AWAITING_LAWYER_SIGNATURE: ClientTimelineStage.VERIFIED,
    CaseStatus.ESCALATED: ClientTimelineStage.VERIFIED,
    CaseStatus.AWAITING_CLIENT_APPROVAL: ClientTimelineStage.AWAITING_YOUR_APPROVAL,
    CaseStatus.READY_TO_SEND: ClientTimelineStage.AWAITING_YOUR_APPROVAL,
    CaseStatus.SENT: ClientTimelineStage.SENT,
    CaseStatus.DEBTOR_REPLIED: ClientTimelineStage.DEBTOR_REPLIED,
    CaseStatus.CLOSED: ClientTimelineStage.DEBTOR_REPLIED,
}


def to_client_timeline_stage(status: CaseStatus) -> ClientTimelineStage:
    """Map an internal CaseStatus deterministically to the 5-stage client timeline."""
    return CASE_STATUS_TO_CLIENT_STAGE[status]


class FieldSource(StrictModel):
    """Reference to the exact source document and fragment supporting a field."""

    document_id: str = Field(min_length=1)
    file_name: str = Field(min_length=1)
    page: int | None = Field(default=None, ge=1)
    fragment: str = Field(min_length=1)


class ExtractedField[T](StrictModel):
    """Extracted value paired with its document source and confidence score."""

    value: T | None = None
    source: FieldSource | None = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)

    def needs_review(self, threshold: float = DEFAULT_CONFIDENCE_THRESHOLD) -> bool:
        """Return True if confidence is below threshold or a non-null value lacks a source."""
        if self.value is None:
            return True
        if self.source is None:
            return True
        return self.confidence < threshold


class PartyInfo(StrictModel):
    """Legal entity details for creditor or debtor."""

    name: ExtractedField[str] = Field(default_factory=lambda: ExtractedField[str]())
    bin: ExtractedField[BINStr] = Field(default_factory=lambda: ExtractedField[BINStr]())
    address: ExtractedField[str] = Field(default_factory=lambda: ExtractedField[str]())
    signatory: ExtractedField[str] = Field(default_factory=lambda: ExtractedField[str]())
    authority: ExtractedField[str] = Field(default_factory=lambda: ExtractedField[str]())


class PartiesBlock(StrictModel):
    """Creditor and debtor party records."""

    creditor: PartyInfo = Field(default_factory=PartyInfo)
    debtor: PartyInfo = Field(default_factory=PartyInfo)


class PenaltyBase(StrEnum):
    """Contractual calculation base for penalty accrual."""

    OVERDUE_AMOUNT = "overdue_amount"
    CONTRACT_TOTAL = "contract_total"
    UNPAID_INSTALLMENT = "unpaid_installment"
    OTHER = "other"


class PenaltyClause(StrictModel):
    """Extracted penalty clause parameters (formula execution happens in code)."""

    rate_percent_per_day: ExtractedField[Decimal] = Field(
        default_factory=lambda: ExtractedField[Decimal]()
    )
    base: ExtractedField[PenaltyBase] = Field(
        default_factory=lambda: ExtractedField[PenaltyBase]()
    )
    cap_percent: ExtractedField[Decimal] = Field(
        default_factory=lambda: ExtractedField[Decimal]()
    )
    clause_reference: ExtractedField[str] = Field(
        default_factory=lambda: ExtractedField[str]()
    )


class ContractBlock(StrictModel):
    """Contract metadata and payment/penalty terms."""

    number: ExtractedField[str] = Field(default_factory=lambda: ExtractedField[str]())
    contract_date: ExtractedField[date] = Field(default_factory=lambda: ExtractedField[date]())
    subject: ExtractedField[str] = Field(default_factory=lambda: ExtractedField[str]())
    payment_term: ExtractedField[str] = Field(default_factory=lambda: ExtractedField[str]())
    payment_due_date: ExtractedField[date] = Field(default_factory=lambda: ExtractedField[date]())
    penalty_clause: PenaltyClause = Field(default_factory=PenaltyClause)


class PrimaryDocumentType(StrEnum):
    """Supported primary accounting/delivery documents."""

    ACT = "act"
    WAYBILL = "waybill"
    INVOICE = "invoice"


class PrimaryDocument(StrictModel):
    """Primary fulfillment document (act, waybill, invoice)."""

    id: UUID
    doc_type: PrimaryDocumentType
    number: ExtractedField[str] = Field(default_factory=lambda: ExtractedField[str]())
    doc_date: ExtractedField[date] = Field(default_factory=lambda: ExtractedField[date]())
    amount_kzt: ExtractedField[MoneyDecimal] = Field(
        default_factory=lambda: ExtractedField[MoneyDecimal]()
    )


class DebtAcknowledgement(StrictModel):
    """Fact of debt acknowledgement extracted from correspondence or reconciliation."""

    id: UUID
    acknowledged_date: ExtractedField[date] = Field(
        default_factory=lambda: ExtractedField[date]()
    )
    summary: ExtractedField[str] = Field(default_factory=lambda: ExtractedField[str]())
    acknowledged_amount_kzt: ExtractedField[MoneyDecimal] | None = None


class CalculatedValue[T](StrictModel):
    """Deterministic calculation output with formula and source references."""

    value: T
    formula: str = Field(min_length=1)
    source_refs: list[FieldSource] = Field(default_factory=list)


class CalculationBlock(StrictModel):
    """Deterministic financial and limitation calculations."""

    principal_kzt: CalculatedValue[MoneyDecimal] | None = None
    penalty_kzt: CalculatedValue[MoneyDecimal] | None = None
    state_duty_kzt: CalculatedValue[MoneyDecimal] | None = None
    limitation_remaining_days: CalculatedValue[int] | None = None
    calculated_at: datetime | None = None


class CriticSeverity(StrEnum):
    """Severity of issues flagged by the critic agent."""

    INFO = "info"
    WARNING = "warning"
    BLOCKER = "blocker"


class CriticNote(StrictModel):
    """Mismatch or unsupported claim detected by the critic agent."""

    id: UUID
    severity: CriticSeverity
    field_path: str = Field(min_length=1)
    message: str = Field(min_length=1)
    resolved: bool = False


class ActorRole(StrEnum):
    """Roles permitted to record decisions in case history."""

    CLIENT = "client"
    LAWYER = "lawyer"
    OPERATOR = "operator"
    SYSTEM = "system"


class DecisionAction(StrEnum):
    """Auditable case decision actions."""

    SUBMIT = "submit"
    ADVANCE = "advance"
    APPROVE_LAWYER_SIGNATURE = "approve_lawyer_signature"
    APPROVE_CLIENT = "approve_client"
    REQUEST_REVISION = "request_revision"
    ESCALATE = "escalate"
    SEND = "send"
    RECORD_REPLY = "record_reply"
    CLOSE = "close"


class DecisionRecord(StrictModel):
    """Immutable entry recording who approved or transitioned a case and when."""

    id: UUID
    actor_id: str = Field(min_length=1)
    actor_role: ActorRole
    action: DecisionAction
    from_status: CaseStatus
    to_status: CaseStatus
    comment: str | None = None
    decided_at: datetime
    audit_log_id: str | None = None


class EscalationNote(StrictModel):
    """Escalation marker raised when an agent is uncertain or a blocker occurs."""

    id: UUID
    reason: str = Field(min_length=1)
    field_path: str | None = None
    created_at: datetime
    resolved: bool = False


class CaseCard(StrictModel):
    """Single source-of-truth contract for a B2B debt recovery case."""

    id: UUID
    schema_version: str = Field(default=CASE_SCHEMA_VERSION)
    status: CaseStatus = Field(default=CaseStatus.INTAKE)
    created_at: datetime
    updated_at: datetime
    parties: PartiesBlock = Field(default_factory=PartiesBlock)
    contract: ContractBlock = Field(default_factory=ContractBlock)
    primary_documents: list[PrimaryDocument] = Field(default_factory=list)
    correspondence: list[DebtAcknowledgement] = Field(default_factory=list)
    calculation: CalculationBlock = Field(default_factory=CalculationBlock)
    critic_notes: list[CriticNote] = Field(default_factory=list)
    decision_history: list[DecisionRecord] = Field(default_factory=list)
    escalation_notes: list[EscalationNote] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_timestamps(self) -> CaseCard:
        if self.updated_at < self.created_at:
            raise ValueError("updated_at cannot precede created_at")
        return self


def _walk_extracted_fields(obj: object, prefix: str, threshold: float, out: list[str]) -> None:
    if isinstance(obj, ExtractedField):
        if obj.needs_review(threshold):
            out.append(prefix)
        return
    if isinstance(obj, BaseModel):
        for field_name in type(obj).model_fields:
            child_path = f"{prefix}.{field_name}" if prefix else field_name
            _walk_extracted_fields(getattr(obj, field_name), child_path, threshold, out)
        return
    if isinstance(obj, list):
        for idx, item in enumerate(obj):
            _walk_extracted_fields(item, f"{prefix}[{idx}]", threshold, out)


def collect_low_confidence_fields(
    case: CaseCard, threshold: float = DEFAULT_CONFIDENCE_THRESHOLD
) -> list[str]:
    """Return dotted field paths of ExtractedFields needing lawyer review."""
    paths: list[str] = []
    _walk_extracted_fields(case, "", threshold, paths)
    return paths
