"""Operational commands. No public sign-up exists: accounts are created here.

    python -m lfai_api.cli create-user --email lawyer@firm.kz --role lawyer
    python -m lfai_api.cli create-user --email cfo@client.kz --role client \\
        --org-name "Romashka LLP" --org-bin 123456789012

The password is read from LFAI_NEW_USER_PASSWORD or prompted; it is never a CLI argument
(arguments leak into shell history and process listings).
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import os
import re
import sys
import uuid
from datetime import UTC, datetime

from sqlalchemy import select

from lfai_api.config import get_settings
from lfai_api.db import USER_ROLES, OrganizationRow, UserRow, build_engine, build_session_factory
from lfai_api.security import hash_password

BIN_RE = re.compile(r"^\d{12}$")


async def create_user(
    *, email: str, role: str, password: str, org_name: str | None, org_bin: str | None
) -> uuid.UUID:
    if role not in USER_ROLES:
        raise SystemExit(f"role must be one of {USER_ROLES}")
    if role == "client" and not (org_name and org_bin):
        raise SystemExit("client accounts require --org-name and --org-bin")
    if role != "client" and (org_name or org_bin):
        raise SystemExit("only client accounts belong to an organization")
    if org_bin and not BIN_RE.match(org_bin):
        raise SystemExit("BIN must be exactly 12 digits")

    engine = build_engine(get_settings().database_url)
    factory = build_session_factory(engine)
    now = datetime.now(tz=UTC)
    try:
        async with factory() as session:
            existing = await session.execute(select(UserRow).where(UserRow.email == email.lower()))
            if existing.scalar_one_or_none():
                raise SystemExit(f"user {email} already exists")
            org_id: uuid.UUID | None = None
            if org_name and org_bin:
                org = (
                    await session.execute(
                        select(OrganizationRow).where(OrganizationRow.bin == org_bin)
                    )
                ).scalar_one_or_none()
                if org is None:
                    org = OrganizationRow(
                        id=uuid.uuid4(), name=org_name, bin=org_bin, created_at=now
                    )
                    session.add(org)
                    await session.flush()
                org_id = org.id
            user = UserRow(
                id=uuid.uuid4(),
                email=email.lower(),
                password_hash=hash_password(password),
                role=role,
                organization_id=org_id,
                is_active=True,
                created_at=now,
            )
            session.add(user)
            await session.commit()
            return user.id
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="lfai_api.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    cu = sub.add_parser("create-user", help="create a platform account")
    cu.add_argument("--email", required=True)
    cu.add_argument("--role", required=True, choices=USER_ROLES)
    cu.add_argument("--org-name")
    cu.add_argument("--org-bin")
    args = parser.parse_args(argv)

    password = os.environ.get("LFAI_NEW_USER_PASSWORD") or getpass.getpass("Password: ")
    try:
        user_id = asyncio.run(
            create_user(
                email=args.email,
                role=args.role,
                password=password,
                org_name=args.org_name,
                org_bin=args.org_bin,
            )
        )
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"created {args.role} {args.email} ({user_id})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
