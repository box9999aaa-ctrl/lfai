FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DEFAULT_TIMEOUT=120 \
    PIP_RETRIES=10

WORKDIR /app

COPY packages/case-schema /app/packages/case-schema
COPY packages/calculator /app/packages/calculator
COPY apps/api /app/apps/api

RUN pip install --upgrade pip && \
    pip install -e /app/packages/case-schema -e /app/packages/calculator -e /app/apps/api

WORKDIR /app/apps/api

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && uvicorn lfai_api.main:app --host 0.0.0.0 --port 8000"]
