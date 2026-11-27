"""Cases API: role table, both human gates, organization isolation, decision journal."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from lfai_api.config import Settings
from lfai_api.db import (
    Base,
    CaseRow,
    DecisionLogRow,
    NotificationRow,
    OrganizationRow,
    RefreshTokenRow,
    UserRow,
)
from lfai_api.main import create_app
from lfai_api.placeholder_pdf import build_placeholder_pdf
from lfai_api.ratelimit import InMemoryRateLimiter
from lfai_api.security import hash_password

PASSWORD = "correct horse battery staple"
SECRET = "t" * 48
TABLES = [
    OrganizationRow.__table__,
    UserRow.__table__,
    RefreshTokenRow.__table__,
    CaseRow.__table__,
    DecisionLogRow.__table__,
    NotificationRow.__table__,
]
USERS = {
    "client": "a",
    "client_b": "b",
    "lawyer": None,
    "operator": None,
}


@pytest_asyncio.fixture
async def engine() -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with eng.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.create_all(c, tables=TABLES))
    now = datetime.now(tz=UTC)
    async with async_sessionmaker(eng, expire_on_commit=False)() as s:
        orgs = {
            "a": OrganizationRow(
                id=uuid.uuid4(), name="ТОО Ромашка", bin="123456789012", created_at=now
            ),
            "b": OrganizationRow(
                id=uuid.uuid4(), name="ТОО Лютик", bin="210987654321", created_at=now
            ),
        }
        s.add_all(orgs.values())
        await s.flush()
        for name, org_key in USERS.items():
            role = "client" if name.startswith("client") else name
            s.add(
                UserRow(
                    id=uuid.uuid4(),
                    email=f"{name}@example.kz",
                    password_hash=hash_password(PASSWORD),
                    role=role,
                    organization_id=orgs[org_key].id if org_key else None,
                    is_active=True,
                    created_at=now,
                )
            )
        await s.commit()
    yield eng
    await eng.dispose()


class Api:
    """Thin wrapper: logs in once per user and keeps their bearer headers."""

    def __init__(self, client: AsyncClient) -> None:
        self.client = client
        self.headers: dict[str, dict[str, str]] = {}

    async def login(self, name: str) -> None:
        res = await self.client.post(
            "/api/v1/auth/login", json={"email": f"{name}@example.kz", "password": PASSWORD}
        )
        assert res.status_code == 200, res.text
        self.headers[name] = {"Authorization": f"Bearer {res.json()['access_token']}"}

    async def call(self, who: str, method: str, url: str, **kw: Any) -> Any:
        return await self.client.request(method, url, headers=self.headers.get(who, {}), **kw)

    async def create_case(self, who: str = "client") -> str:
        res = await self.call(
            who,
            "POST",
            "/api/v1/cases",
            json={"debtor_name": "ТОО Должник", "debtor_bin": "111222333444"},
        )
        assert res.status_code == 201, res.text
        return str(res.json()["id"])

    async def move(
        self, who: str, case_id: str, action: str, to: str, comment: str | None = None
    ) -> Any:
        return await self.call(
            who,
            "POST",
            f"/api/v1/cases/{case_id}/transitions",
            json={"action": action, "to_status": to, "comment": comment},
        )

    async def advance_to_signature(self, case_id: str) -> None:
        for target in (
            "qualifying",
            "extracting",
            "calculating",
            "drafting",
            "critiquing",
            "awaiting_lawyer_signature",
        ):
            res = await self.move("operator", case_id, "advance", target)
            assert res.status_code == 200, res.text


@pytest_asyncio.fixture
async def api(engine: AsyncEngine) -> AsyncIterator[Api]:
    settings = Settings(auth_secret=SECRET)  # type: ignore[arg-type]
    app = create_app(settings=settings, engine=engine, rate_limiter=InMemoryRateLimiter())
    async with (
        AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as client,
        app.router.lifespan_context(app),
    ):
        wrapper = Api(client)
        for name in USERS:
            await wrapper.login(name)
        yield wrapper


@pytest.mark.asyncio
async def test_anonymous_and_wrong_roles_are_rejected(api: Api) -> None:
    assert (await api.call("nobody", "GET", "/api/v1/cases")).status_code == 401
    assert (await api.call("nobody", "GET", "/api/v1/notifications")).status_code == 401
    bad = await api.call("operator", "POST", "/api/v1/cases", json={"debtor_name": "ТОО Х"})
    assert bad.status_code == 403
    assert (
        await api.call("lawyer", "POST", "/api/v1/cases", json={"debtor_name": "ТОО Х"})
    ).status_code == 403
    invalid = await api.call(
        "client", "POST", "/api/v1/cases", json={"debtor_name": "ТОО Х", "debtor_bin": "12"}
    )
    assert invalid.status_code == 422


@pytest.mark.asyncio
async def test_full_path_to_sent_with_both_gates_and_journal(api: Api, engine: AsyncEngine) -> None:
    case_id = await api.create_case()
    await api.advance_to_signature(case_id)

    assert (
        await api.move("lawyer", case_id, "approve_lawyer_signature", "awaiting_client_approval")
    ).status_code == 200
    approved = await api.move("client", case_id, "approve_client", "ready_to_send")
    assert approved.status_code == 200
    assert approved.json()["summary"]["status"] == "ready_to_send"
    assert (await api.move("operator", case_id, "send", "sent")).status_code == 200
    assert (
        await api.move("operator", case_id, "record_reply", "debtor_replied")
    ).status_code == 200
    closed = await api.move("lawyer", case_id, "close", "closed", "Долг погашен")
    assert closed.status_code == 200

    async with async_sessionmaker(engine)() as s:
        actions = (
            (
                await s.execute(
                    select(DecisionLogRow.action)
                    .where(DecisionLogRow.case_id == uuid.UUID(case_id))
                    .order_by(DecisionLogRow.decided_at, DecisionLogRow.action)
                )
            )
            .scalars()
            .all()
        )
        total = await s.scalar(select(func.count()).select_from(DecisionLogRow))
    # submit + 6 advances + lawyer + client + send + reply + close
    assert total == 12
    assert {"submit", "approve_lawyer_signature", "approve_client", "send"} <= set(actions)

    row = (await api.call("lawyer", "GET", f"/api/v1/cases/{case_id}")).json()
    history = row["case"]["decision_history"]
    assert len(history) == 12
    assert [h["action"] for h in history].count("approve_client") == 1


@pytest.mark.asyncio
async def test_gates_cannot_be_bypassed(api: Api) -> None:
    case_id = await api.create_case()
    await api.advance_to_signature(case_id)

    # The client cannot approve before the lawyer signed: wrong status, not wrong role.
    early = await api.move("client", case_id, "approve_client", "ready_to_send")
    assert early.status_code == 409
    # The client cannot sign; the lawyer cannot approve on the client's behalf.
    assert (
        await api.move("client", case_id, "approve_lawyer_signature", "awaiting_client_approval")
    ).status_code == 403
    assert (await api.move("lawyer", case_id, "approve_client", "ready_to_send")).status_code == 403
    # An operator cannot sign and cannot push the case past the gates with "advance".
    assert (
        await api.move("operator", case_id, "approve_lawyer_signature", "awaiting_client_approval")
    ).status_code == 403
    for target in ("awaiting_client_approval", "ready_to_send", "sent"):
        res = await api.move("operator", case_id, "advance", target)
        assert res.status_code in (403, 409), (target, res.text)

    # Still waiting for the lawyer: nothing above changed the status.
    detail = (await api.call("lawyer", "GET", f"/api/v1/cases/{case_id}")).json()
    assert detail["summary"]["status"] == "awaiting_lawyer_signature"

    # Skipping stages is refused too.
    other = await api.create_case()
    skip = await api.move("operator", other, "advance", "awaiting_lawyer_signature")
    assert skip.status_code == 409


@pytest.mark.asyncio
async def test_revision_resets_both_gates(api: Api) -> None:
    case_id = await api.create_case()
    await api.advance_to_signature(case_id)
    await api.move("lawyer", case_id, "approve_lawyer_signature", "awaiting_client_approval")

    no_comment = await api.move("client", case_id, "request_revision", "drafting")
    assert no_comment.status_code == 422
    revised = await api.move("client", case_id, "request_revision", "drafting", "Неверная сумма")
    assert revised.status_code == 200

    # A new cycle needs a new signature: the old one does not carry over.
    for target in ("critiquing", "awaiting_lawyer_signature"):
        assert (await api.move("operator", case_id, "advance", target)).status_code == 200
    stale = await api.move("client", case_id, "approve_client", "ready_to_send")
    assert stale.status_code == 409
    assert (
        await api.move("lawyer", case_id, "approve_lawyer_signature", "awaiting_client_approval")
    ).status_code == 200
    assert (await api.move("client", case_id, "approve_client", "ready_to_send")).status_code == 200


@pytest.mark.asyncio
async def test_organizations_are_isolated(api: Api) -> None:
    case_id = await api.create_case("client")

    assert (await api.call("client_b", "GET", f"/api/v1/cases/{case_id}")).status_code == 404
    assert (
        await api.call("client_b", "GET", f"/api/v1/cases/{case_id}/document")
    ).status_code == 404
    assert (
        await api.move("client_b", case_id, "approve_client", "ready_to_send")
    ).status_code == 404
    assert (await api.call("client_b", "GET", "/api/v1/cases")).json() == []
    assert len((await api.call("client", "GET", "/api/v1/cases")).json()) == 1
    assert len((await api.call("lawyer", "GET", "/api/v1/cases")).json()) == 1
    # A case id that does not exist looks identical to someone else's case.
    ghost = await api.call("client", "GET", f"/api/v1/cases/{uuid.uuid4()}")
    assert ghost.status_code == 404


@pytest.mark.asyncio
async def test_client_does_not_see_internal_notes_or_staff_comments(
    api: Api, engine: AsyncEngine
) -> None:
    case_id = await api.create_case()
    escalated = await api.move("operator", case_id, "escalate", "escalated", "Нет акта сверки")
    assert escalated.status_code == 200
    async with async_sessionmaker(engine)() as s:
        row = (await s.execute(select(CaseRow))).scalar_one()
        payload = dict(row.payload)
        payload["critic_notes"] = [
            {
                "id": str(uuid.uuid4()),
                "severity": "blocker",
                "field_path": "contract.number",
                "message": "Внутренняя заметка критика",
                "resolved": False,
            }
        ]
        payload["escalation_notes"] = [
            {
                "id": str(uuid.uuid4()),
                "reason": "Внутренняя причина",
                "created_at": datetime.now(tz=UTC).isoformat(),
                "resolved": False,
            }
        ]
        row.payload = payload
        await s.commit()

    staff = (await api.call("lawyer", "GET", f"/api/v1/cases/{case_id}")).json()["case"]
    assert staff["critic_notes"] and staff["escalation_notes"]
    mine = (await api.call("client", "GET", f"/api/v1/cases/{case_id}")).json()["case"]
    assert mine["critic_notes"] == [] and mine["escalation_notes"] == []
    assert "Нет акта сверки" not in str(mine)
    assert all(h["actor_id"] == "staff" for h in mine["decision_history"][1:])


@pytest.mark.asyncio
async def test_available_actions_follow_role_and_status(api: Api) -> None:
    case_id = await api.create_case()
    await api.advance_to_signature(case_id)

    def acts(detail: Any) -> set[str]:
        return {a["action"] for a in detail.json()["available_actions"]}

    assert "approve_lawyer_signature" in acts(
        await api.call("lawyer", "GET", f"/api/v1/cases/{case_id}")
    )
    assert "approve_lawyer_signature" not in acts(
        await api.call("operator", "GET", f"/api/v1/cases/{case_id}")
    )
    assert acts(await api.call("client", "GET", f"/api/v1/cases/{case_id}")) == set()
    await api.move("lawyer", case_id, "approve_lawyer_signature", "awaiting_client_approval")
    assert acts(await api.call("client", "GET", f"/api/v1/cases/{case_id}")) == {
        "approve_client",
        "request_revision",
    }


@pytest.mark.asyncio
async def test_queue_filter_and_attention(api: Api) -> None:
    waiting = await api.create_case()
    await api.advance_to_signature(waiting)
    fresh = await api.create_case()

    lawyer_queue = (await api.call("lawyer", "GET", "/api/v1/cases?attention=true")).json()
    assert [c["id"] for c in lawyer_queue] == [waiting]
    assert lawyer_queue[0]["needs_attention"] is True
    operator_queue = (await api.call("operator", "GET", "/api/v1/cases?attention=true")).json()
    assert [c["id"] for c in operator_queue] == [fresh]
    assert (await api.call("client", "GET", "/api/v1/cases?attention=true")).json() == []


@pytest.mark.asyncio
async def test_placeholder_document_availability(api: Api) -> None:
    case_id = await api.create_case()
    assert (await api.call("lawyer", "GET", f"/api/v1/cases/{case_id}/document")).status_code == 404
    await api.advance_to_signature(case_id)

    staff_doc = await api.call("lawyer", "GET", f"/api/v1/cases/{case_id}/document")
    assert staff_doc.status_code == 200
    assert staff_doc.headers["content-type"] == "application/pdf"
    assert staff_doc.content.startswith(b"%PDF-")
    # The client never sees an unsigned document.
    assert (await api.call("client", "GET", f"/api/v1/cases/{case_id}/document")).status_code == 404

    await api.move("lawyer", case_id, "approve_lawyer_signature", "awaiting_client_approval")
    assert (await api.call("client", "GET", f"/api/v1/cases/{case_id}/document")).status_code == 200


@pytest.mark.asyncio
async def test_notifications_reach_the_right_people(api: Api) -> None:
    case_id = await api.create_case()
    await api.advance_to_signature(case_id)

    lawyer = (await api.call("lawyer", "GET", "/api/v1/notifications")).json()
    assert [n["kind"] for n in lawyer] == ["awaiting_lawyer_signature"]
    assert (await api.call("client", "GET", "/api/v1/notifications")).json() == []

    await api.move("lawyer", case_id, "approve_lawyer_signature", "awaiting_client_approval")
    mine = (await api.call("client", "GET", "/api/v1/notifications?unread=true")).json()
    assert [n["kind"] for n in mine] == ["awaiting_client_approval"]
    assert (await api.call("client_b", "GET", "/api/v1/notifications")).json() == []

    nid = mine[0]["id"]
    assert (
        await api.call("client_b", "POST", f"/api/v1/notifications/{nid}/read")
    ).status_code == 404
    assert (
        await api.call("client", "POST", f"/api/v1/notifications/{nid}/read")
    ).status_code == 204
    assert (await api.call("client", "GET", "/api/v1/notifications?unread=true")).json() == []


def test_placeholder_pdf_is_structurally_valid() -> None:
    pdf = build_placeholder_pdf("abc")
    assert pdf.startswith(b"%PDF-1.4") and pdf.rstrip().endswith(b"%%EOF")
    startxref = int(pdf.rsplit(b"startxref\n", 1)[1].split(b"\n", 1)[0])
    assert pdf[startxref : startxref + 4] == b"xref"
    # every object offset in the table points at its "N 0 obj" header
    table = pdf[startxref:].split(b"\n")[3:8]
    for number, entry in enumerate(table, start=1):
        offset = int(entry[:10])
        assert pdf[offset:].startswith(f"{number} 0 obj".encode())
    assert b"not a legal document" in pdf
