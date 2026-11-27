"""Cases, the human gates and the decision journal (phase 3).

Everything that changes a case status goes through ``available_options``: one table of
who may do what from which status. The state machine in ``lfai_schema`` then validates
the transition and the two gates (lawyer signature, then client approval) a second time,
so a bug in this table cannot open a gate by itself.

The system never contacts a debtor. ``send`` only records that a human did.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from lfai_api.auth import Principal, PrincipalDep, get_session
from lfai_api.db import CaseRow, DecisionLogRow, NotificationRow, OrganizationRow
from lfai_api.placeholder_pdf import build_placeholder_pdf
from lfai_schema import (
    ALLOWED_TRANSITIONS,
    ActorRole,
    CaseCard,
    CaseStatus,
    DecisionAction,
    DecisionRecord,
    ExtractedField,
    GateViolationError,
    InvalidTransitionError,
    PartiesBlock,
    PartyInfo,
    collect_low_confidence_fields,
    to_client_timeline_stage,
    transition_case_status,
)

router = APIRouter(prefix="/api/v1", tags=["cases"])
SessionDep = Annotated[AsyncSession, Depends(get_session)]

# Statuses where the preparation pipeline is run by a person (phase 2 will automate it).
_PREPARATION = frozenset(
    {
        CaseStatus.INTAKE,
        CaseStatus.QUALIFYING,
        CaseStatus.EXTRACTING,
        CaseStatus.CALCULATING,
        CaseStatus.DRAFTING,
        CaseStatus.CRITIQUING,
    }
)
_NO_ADVANCE = frozenset(
    {
        CaseStatus.AWAITING_LAWYER_SIGNATURE,
        CaseStatus.AWAITING_CLIENT_APPROVAL,
        CaseStatus.READY_TO_SEND,
        CaseStatus.SENT,
        CaseStatus.DEBTOR_REPLIED,
        CaseStatus.CLOSED,
    }
)
_ADVANCE_TARGETS = frozenset(
    {
        CaseStatus.QUALIFYING,
        CaseStatus.EXTRACTING,
        CaseStatus.CALCULATING,
        CaseStatus.DRAFTING,
        CaseStatus.CRITIQUING,
        CaseStatus.AWAITING_LAWYER_SIGNATURE,
    }
)
_CLOSABLE = frozenset(
    {CaseStatus.QUALIFYING, CaseStatus.SENT, CaseStatus.DEBTOR_REPLIED, CaseStatus.ESCALATED}
)
# The document exists from the lawyer's desk on; a client gets it only once it is signed.
_DOC_STAFF = frozenset(
    {
        CaseStatus.AWAITING_LAWYER_SIGNATURE,
        CaseStatus.AWAITING_CLIENT_APPROVAL,
        CaseStatus.READY_TO_SEND,
        CaseStatus.SENT,
        CaseStatus.DEBTOR_REPLIED,
    }
)
_DOC_CLIENT = _DOC_STAFF - {CaseStatus.AWAITING_LAWYER_SIGNATURE}


@dataclass(frozen=True)
class ActionOption:
    action: DecisionAction
    to_status: CaseStatus
    comment_required: bool = False


class ActionOptionOut(BaseModel):
    action: DecisionAction
    to_status: CaseStatus
    comment_required: bool


def available_options(current: CaseStatus, role: str) -> list[ActionOption]:
    """The only place that says who may move a case where."""
    out: list[ActionOption] = []
    allowed = ALLOWED_TRANSITIONS[current]
    if role == "lawyer" and current == CaseStatus.AWAITING_LAWYER_SIGNATURE:
        out.append(
            ActionOption(
                DecisionAction.APPROVE_LAWYER_SIGNATURE, CaseStatus.AWAITING_CLIENT_APPROVAL
            )
        )
        out.append(ActionOption(DecisionAction.REQUEST_REVISION, CaseStatus.DRAFTING, True))
    if role == "client" and current == CaseStatus.AWAITING_CLIENT_APPROVAL:
        out.append(ActionOption(DecisionAction.APPROVE_CLIENT, CaseStatus.READY_TO_SEND))
        out.append(ActionOption(DecisionAction.REQUEST_REVISION, CaseStatus.DRAFTING, True))
    if role in ("lawyer", "operator"):
        if current not in _NO_ADVANCE:
            for target in sorted(allowed & _ADVANCE_TARGETS, key=lambda s: s.value):
                out.append(ActionOption(DecisionAction.ADVANCE, target))
        if current == CaseStatus.READY_TO_SEND:
            out.append(ActionOption(DecisionAction.SEND, CaseStatus.SENT))
        if current == CaseStatus.SENT:
            out.append(ActionOption(DecisionAction.RECORD_REPLY, CaseStatus.DEBTOR_REPLIED))
        if CaseStatus.ESCALATED in allowed:
            out.append(ActionOption(DecisionAction.ESCALATE, CaseStatus.ESCALATED, True))
        if current in _CLOSABLE:
            out.append(ActionOption(DecisionAction.CLOSE, CaseStatus.CLOSED, True))
    return out


def needs_attention(current: CaseStatus, role: str) -> bool:
    if role == "client":
        return current == CaseStatus.AWAITING_CLIENT_APPROVAL
    if role == "lawyer":
        return current in (CaseStatus.AWAITING_LAWYER_SIGNATURE, CaseStatus.ESCALATED)
    return current in _PREPARATION or current in (
        CaseStatus.ESCALATED,
        CaseStatus.READY_TO_SEND,
        CaseStatus.DEBTOR_REPLIED,
    )


def _attention_statuses(role: str) -> list[str]:
    return [s.value for s in CaseStatus if needs_attention(s, role)]


def _now() -> datetime:
    return datetime.now(tz=UTC)


# --- schemas ---------------------------------------------------------------------------


class CreateCaseRequest(BaseModel):
    debtor_name: str = Field(min_length=2, max_length=255)
    debtor_bin: str | None = Field(default=None, pattern=r"^\d{12}$")
    contract_number: str | None = Field(default=None, max_length=100)
    contract_date: date | None = None


class TransitionRequest(BaseModel):
    action: DecisionAction
    to_status: CaseStatus
    comment: str | None = Field(default=None, max_length=2000)


class CaseSummary(BaseModel):
    id: uuid.UUID
    status: CaseStatus
    client_stage: str
    debtor_name: str | None
    debtor_bin: str | None
    contract_number: str | None
    created_at: datetime
    updated_at: datetime
    needs_attention: bool


class CaseDetail(BaseModel):
    summary: CaseSummary
    case: dict[str, Any]
    available_actions: list[ActionOptionOut]
    document_available: bool
    review_fields: list[str]


class NotificationOut(BaseModel):
    id: uuid.UUID
    case_id: uuid.UUID
    kind: str
    created_at: datetime
    read: bool


# --- helpers ---------------------------------------------------------------------------


def _card(row: CaseRow) -> CaseCard:
    return CaseCard.model_validate(row.payload)


def _summary(row: CaseRow, role: str) -> CaseSummary:
    card = _card(row)
    return CaseSummary(
        id=card.id,
        status=card.status,
        client_stage=to_client_timeline_stage(card.status).value,
        debtor_name=card.parties.debtor.name.value,
        debtor_bin=card.parties.debtor.bin.value,
        contract_number=card.contract.number.value,
        created_at=card.created_at,
        updated_at=card.updated_at,
        needs_attention=needs_attention(card.status, role),
    )


def _client_view(card: CaseCard) -> dict[str, Any]:
    """What a creditor may see: no critic notes, no escalation notes, no staff comments."""
    data = card.model_dump(mode="json")
    data["critic_notes"] = []
    data["escalation_notes"] = []
    for record in data["decision_history"]:
        if record["actor_role"] != "client":
            record["comment"] = None
            record["actor_id"] = "staff"
    return data


def _not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")


async def _load(
    session: AsyncSession, case_id: uuid.UUID, principal: Principal, *, lock: bool = False
) -> CaseRow:
    stmt = select(CaseRow).where(CaseRow.id == case_id)
    if lock:
        stmt = stmt.with_for_update()
    row = (await session.execute(stmt)).scalar_one_or_none()
    if row is None:
        raise _not_found()
    if principal.role == "client" and (
        principal.organization_id is None or row.organization_id != principal.organization_id
    ):
        # 404, not 403: a creditor must not learn that someone else's case exists.
        raise _not_found()
    return row


def _notify(
    session: AsyncSession,
    *,
    role: str,
    case_id: uuid.UUID,
    org_id: uuid.UUID | None,
    kind: str,
    now: datetime,
) -> None:
    session.add(
        NotificationRow(
            id=uuid.uuid4(),
            recipient_role=role,
            organization_id=org_id if role == "client" else None,
            case_id=case_id,
            kind=kind,
            created_at=now,
        )
    )


def _notifications_for(
    session: AsyncSession,
    *,
    option: ActionOption,
    actor_role: str,
    case_id: uuid.UUID,
    org_id: uuid.UUID | None,
    now: datetime,
) -> None:
    def to(role: str, kind: str) -> None:
        _notify(session, role=role, case_id=case_id, org_id=org_id, kind=kind, now=now)

    target = option.to_status
    if target == CaseStatus.AWAITING_LAWYER_SIGNATURE:
        to("lawyer", "awaiting_lawyer_signature")
    elif target == CaseStatus.AWAITING_CLIENT_APPROVAL:
        to("client", "awaiting_client_approval")
    elif option.action == DecisionAction.REQUEST_REVISION:
        to("operator", "revision_requested")
        if actor_role == "client":
            to("lawyer", "revision_requested")
    elif target == CaseStatus.READY_TO_SEND:
        to("operator", "ready_to_send")
    elif target == CaseStatus.ESCALATED:
        to("lawyer", "escalated")
    elif target == CaseStatus.SENT:
        to("client", "sent")
    elif target == CaseStatus.DEBTOR_REPLIED:
        to("client", "debtor_replied")
        to("lawyer", "debtor_replied")


# --- case endpoints --------------------------------------------------------------------


@router.post("/cases", response_model=CaseSummary, status_code=status.HTTP_201_CREATED)
async def create_case(
    body: CreateCaseRequest, principal: PrincipalDep, session: SessionDep
) -> CaseSummary:
    if principal.role != "client" or principal.organization_id is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
    org = await session.get(OrganizationRow, principal.organization_id)
    if org is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    now = _now()
    case_id = uuid.uuid4()
    # Typed in by the client, so no document source: needs_review() flags every field
    # and the lawyer verifies them against the real documents.
    parties = PartiesBlock(
        creditor=PartyInfo(
            name=ExtractedField[str](value=org.name, confidence=1.0),
            bin=ExtractedField(value=org.bin, confidence=1.0) if org.bin else ExtractedField(),
        ),
        debtor=PartyInfo(
            name=ExtractedField[str](value=body.debtor_name.strip(), confidence=1.0),
            bin=ExtractedField(value=body.debtor_bin, confidence=1.0)
            if body.debtor_bin
            else ExtractedField(),
        ),
    )
    card = CaseCard(
        id=case_id,
        created_at=now,
        updated_at=now,
        parties=parties,
        decision_history=[
            DecisionRecord(
                id=uuid.uuid4(),
                actor_id=str(principal.user_id),
                actor_role=ActorRole.CLIENT,
                action=DecisionAction.SUBMIT,
                from_status=CaseStatus.INTAKE,
                to_status=CaseStatus.INTAKE,
                decided_at=now,
            )
        ],
    )
    if body.contract_number:
        card.contract.number = ExtractedField[str](value=body.contract_number, confidence=1.0)
    if body.contract_date:
        card.contract.contract_date = ExtractedField[date](value=body.contract_date, confidence=1.0)
    row = CaseRow(
        id=case_id,
        status=card.status.value,
        schema_version=card.schema_version,
        payload=card.model_dump(mode="json"),
        organization_id=principal.organization_id,
        created_at=now,
        updated_at=now,
    )
    session.add(row)
    await session.flush()
    first = card.decision_history[0]
    session.add(
        DecisionLogRow(
            id=first.id,
            case_id=case_id,
            actor_id=first.actor_id,
            actor_role=first.actor_role.value,
            action=first.action.value,
            from_status=first.from_status.value,
            to_status=first.to_status.value,
            comment=None,
            decided_at=now,
        )
    )
    _notify(session, role="operator", case_id=case_id, org_id=None, kind="case_created", now=now)
    await session.commit()
    return _summary(row, principal.role)


@router.get("/cases", response_model=list[CaseSummary])
async def list_cases(
    principal: PrincipalDep,
    session: SessionDep,
    attention: Annotated[bool, Query(description="Only cases that wait for this role")] = False,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[CaseSummary]:
    stmt = select(CaseRow).order_by(CaseRow.updated_at.desc()).limit(limit).offset(offset)
    if principal.role == "client":
        if principal.organization_id is None:
            return []
        stmt = stmt.where(CaseRow.organization_id == principal.organization_id)
    if attention:
        stmt = stmt.where(CaseRow.status.in_(_attention_statuses(principal.role)))
    rows = (await session.execute(stmt)).scalars().all()
    return [_summary(r, principal.role) for r in rows]


@router.get("/cases/{case_id}", response_model=CaseDetail)
async def get_case(case_id: uuid.UUID, principal: PrincipalDep, session: SessionDep) -> CaseDetail:
    row = await _load(session, case_id, principal)
    card = _card(row)
    docs = _DOC_CLIENT if principal.role == "client" else _DOC_STAFF
    return CaseDetail(
        summary=_summary(row, principal.role),
        case=_client_view(card) if principal.role == "client" else card.model_dump(mode="json"),
        available_actions=[
            ActionOptionOut(
                action=o.action, to_status=o.to_status, comment_required=o.comment_required
            )
            for o in available_options(card.status, principal.role)
        ],
        document_available=card.status in docs,
        review_fields=[] if principal.role == "client" else collect_low_confidence_fields(card),
    )


@router.post("/cases/{case_id}/transitions", response_model=CaseDetail)
async def transition(
    case_id: uuid.UUID, body: TransitionRequest, principal: PrincipalDep, session: SessionDep
) -> CaseDetail:
    row = await _load(session, case_id, principal, lock=True)
    card = _card(row)

    option = next(
        (
            o
            for o in available_options(card.status, principal.role)
            if o.action == body.action and o.to_status == body.to_status
        ),
        None,
    )
    if option is None:
        # Wrong role and wrong status are told apart: the first is a 403, the second a 409.
        if not any(
            o.action == body.action and o.to_status == body.to_status
            for status_ in CaseStatus
            for o in available_options(status_, principal.role)
        ):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Action {body.action.value} is not available from {card.status.value}",
        )

    comment = (body.comment or "").strip() or None
    if option.comment_required and not comment:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="A comment is required"
        )

    now = _now()
    decision = DecisionRecord(
        id=uuid.uuid4(),
        actor_id=str(principal.user_id),
        actor_role=ActorRole(principal.role),
        action=option.action,
        from_status=card.status,
        to_status=option.to_status,
        comment=comment,
        decided_at=now,
    )
    try:
        updated = transition_case_status(card, option.to_status, decision)
    except (GateViolationError, InvalidTransitionError) as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    updated = updated.model_copy(update={"updated_at": now})
    row.status = updated.status.value
    row.payload = updated.model_dump(mode="json")
    row.updated_at = now
    session.add(
        DecisionLogRow(
            id=decision.id,
            case_id=case_id,
            actor_id=decision.actor_id,
            actor_role=decision.actor_role.value,
            action=decision.action.value,
            from_status=decision.from_status.value,
            to_status=decision.to_status.value,
            comment=comment,
            decided_at=now,
        )
    )
    _notifications_for(
        session,
        option=option,
        actor_role=principal.role,
        case_id=case_id,
        org_id=row.organization_id,
        now=now,
    )
    await session.commit()
    return await get_case(case_id, principal, session)


@router.get("/cases/{case_id}/document")
async def case_document(
    case_id: uuid.UUID, principal: PrincipalDep, session: SessionDep
) -> Response:
    row = await _load(session, case_id, principal)
    card = _card(row)
    allowed = _DOC_CLIENT if principal.role == "client" else _DOC_STAFF
    if card.status not in allowed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No document yet")
    return Response(
        content=build_placeholder_pdf(str(card.id)),
        media_type="application/pdf",
        headers={"Content-Disposition": 'inline; filename="draft-placeholder.pdf"'},
    )


# --- notifications ---------------------------------------------------------------------


def _notification_filter(principal: Principal) -> Any:
    if principal.role == "client":
        return (NotificationRow.recipient_role == "client") & (
            NotificationRow.organization_id == principal.organization_id
        )
    return NotificationRow.recipient_role == principal.role


@router.get("/notifications", response_model=list[NotificationOut])
async def list_notifications(
    principal: PrincipalDep,
    session: SessionDep,
    unread: Annotated[bool, Query()] = False,
) -> list[NotificationOut]:
    if principal.role == "client" and principal.organization_id is None:
        return []
    stmt = (
        select(NotificationRow)
        .where(_notification_filter(principal))
        .order_by(NotificationRow.created_at.desc())
        .limit(100)
    )
    if unread:
        stmt = stmt.where(NotificationRow.read_at.is_(None))
    rows = (await session.execute(stmt)).scalars().all()
    return [
        NotificationOut(
            id=r.id,
            case_id=r.case_id,
            kind=r.kind,
            created_at=r.created_at,
            read=r.read_at is not None,
        )
        for r in rows
    ]


@router.post("/notifications/{notification_id}/read", status_code=status.HTTP_204_NO_CONTENT)
async def mark_read(
    notification_id: uuid.UUID, principal: PrincipalDep, session: SessionDep
) -> Response:
    row = (
        await session.execute(
            select(NotificationRow).where(
                NotificationRow.id == notification_id, _notification_filter(principal)
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    if row.read_at is None:
        row.read_at = _now()
        await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
