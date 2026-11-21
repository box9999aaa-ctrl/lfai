"""Case status finite state machine enforcing mandatory lawyer and client gates."""

from __future__ import annotations

from lfai_schema.case_card import (
    ActorRole,
    CaseCard,
    CaseStatus,
    DecisionAction,
    DecisionRecord,
)


class GateViolationError(RuntimeError):
    """Raised when attempting to dispatch without lawyer signature and client approval."""


class InvalidTransitionError(ValueError):
    """Raised when attempting an illegal state transition in the case state machine."""


ALLOWED_TRANSITIONS: dict[CaseStatus, frozenset[CaseStatus]] = {
    CaseStatus.INTAKE: frozenset({CaseStatus.QUALIFYING, CaseStatus.ESCALATED}),
    CaseStatus.QUALIFYING: frozenset(
        {CaseStatus.EXTRACTING, CaseStatus.ESCALATED, CaseStatus.CLOSED}
    ),
    CaseStatus.EXTRACTING: frozenset({CaseStatus.CALCULATING, CaseStatus.ESCALATED}),
    CaseStatus.CALCULATING: frozenset({CaseStatus.DRAFTING, CaseStatus.ESCALATED}),
    CaseStatus.DRAFTING: frozenset({CaseStatus.CRITIQUING, CaseStatus.ESCALATED}),
    CaseStatus.CRITIQUING: frozenset(
        {CaseStatus.AWAITING_LAWYER_SIGNATURE, CaseStatus.DRAFTING, CaseStatus.ESCALATED}
    ),
    CaseStatus.AWAITING_LAWYER_SIGNATURE: frozenset(
        {CaseStatus.AWAITING_CLIENT_APPROVAL, CaseStatus.DRAFTING, CaseStatus.ESCALATED}
    ),
    CaseStatus.AWAITING_CLIENT_APPROVAL: frozenset(
        {CaseStatus.READY_TO_SEND, CaseStatus.DRAFTING, CaseStatus.ESCALATED}
    ),
    CaseStatus.READY_TO_SEND: frozenset({CaseStatus.SENT, CaseStatus.ESCALATED}),
    CaseStatus.SENT: frozenset({CaseStatus.DEBTOR_REPLIED, CaseStatus.CLOSED}),
    CaseStatus.DEBTOR_REPLIED: frozenset({CaseStatus.CLOSED, CaseStatus.ESCALATED}),
    CaseStatus.ESCALATED: frozenset(
        {
            CaseStatus.EXTRACTING,
            CaseStatus.CALCULATING,
            CaseStatus.DRAFTING,
            CaseStatus.AWAITING_LAWYER_SIGNATURE,
            CaseStatus.CLOSED,
        }
    ),
    CaseStatus.CLOSED: frozenset(),
}

_SEND_GUARDED_STATUSES = frozenset({CaseStatus.READY_TO_SEND, CaseStatus.SENT})


def assert_both_gates_passed(decision_history: list[DecisionRecord]) -> None:
    """Verify current cycle has lawyer signature followed by client approval."""
    lawyer_signed = False
    client_approved = False

    for record in decision_history:
        if record.action == DecisionAction.REQUEST_REVISION or record.to_status in {
            CaseStatus.DRAFTING,
            CaseStatus.CALCULATING,
            CaseStatus.EXTRACTING,
            CaseStatus.ESCALATED,
        }:
            lawyer_signed = False
            client_approved = False
            continue

        if (
            record.action == DecisionAction.APPROVE_LAWYER_SIGNATURE
            and record.actor_role == ActorRole.LAWYER
            and record.from_status == CaseStatus.AWAITING_LAWYER_SIGNATURE
            and record.to_status == CaseStatus.AWAITING_CLIENT_APPROVAL
        ):
            lawyer_signed = True
            client_approved = False
        elif (
            lawyer_signed
            and record.action == DecisionAction.APPROVE_CLIENT
            and record.actor_role == ActorRole.CLIENT
            and record.from_status == CaseStatus.AWAITING_CLIENT_APPROVAL
            and record.to_status == CaseStatus.READY_TO_SEND
        ):
            client_approved = True

    if not lawyer_signed or not client_approved:
        raise GateViolationError(
            "Cannot ready or send document without both lawyer signature and client approval."
        )


def transition_case_status(
    case: CaseCard, target: CaseStatus, decision: DecisionRecord
) -> CaseCard:
    """Apply a validated state transition and enforce mandatory human gates."""
    if decision.from_status != case.status or decision.to_status != target:
        raise InvalidTransitionError(
            f"Decision record mismatch: {decision.from_status} -> {decision.to_status}, "
            f"expected {case.status} -> {target}"
        )

    if target in _SEND_GUARDED_STATUSES:
        updated_history = [*case.decision_history, decision]
        assert_both_gates_passed(updated_history)

    allowed = ALLOWED_TRANSITIONS[case.status]
    if target not in allowed:
        raise InvalidTransitionError(f"Transition {case.status} -> {target} is not allowed")

    if target == CaseStatus.AWAITING_CLIENT_APPROVAL and (
        decision.action != DecisionAction.APPROVE_LAWYER_SIGNATURE
        or decision.actor_role != ActorRole.LAWYER
    ):
        raise GateViolationError("Entering client approval gate requires lawyer signature")

    return case.model_copy(
        update={
            "status": target,
            "updated_at": max(case.updated_at, decision.decided_at),
            "decision_history": [*case.decision_history, decision],
        }
    )
