.PHONY: dev dev-d down logs lint test e2e schema-sync check-schema migrate

PNPM := corepack pnpm

dev:
	docker compose up --build

dev-d:
	docker compose up --build -d

down:
	docker compose down

logs:
	docker compose logs -f

schema-sync:
	uv run --project apps/api python packages/case-schema/scripts/export_schema.py

check-schema:
	uv run --project apps/api python packages/case-schema/scripts/export_schema.py --check

lint:
	uv run --project apps/api ruff check
	uv run --project apps/api mypy -p lfai_schema -p lfai_calc -p lfai_api -p evals.golden_set
	$(PNPM) check:i18n
	$(PNPM) lint
	$(PNPM) typecheck

test:
	uv run --project apps/api pytest

e2e:
	$(PNPM) e2e

migrate:
	docker compose exec api alembic -c /app/apps/api/alembic.ini upgrade head
