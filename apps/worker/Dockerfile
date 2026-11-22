FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DEFAULT_TIMEOUT=120 \
    PIP_RETRIES=10

WORKDIR /app

COPY packages/case-schema /app/packages/case-schema
COPY apps/worker /app/apps/worker

RUN pip install --upgrade pip && \
    pip install -e /app/packages/case-schema -e /app/apps/worker

CMD ["arq", "lfai_worker.main.WorkerSettings"]
