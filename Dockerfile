# Dedicated Docker image for Eskanban background ingestion worker
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN groupadd --system --gid 10001 eskanban \
    && useradd --system --uid 10001 --gid eskanban --home-dir /app eskanban

COPY apps/api/requirements.txt ./requirements.txt

RUN pip install --no-cache-dir --retries 10 --timeout 180 -r requirements.txt

COPY apps/api/alembic ./alembic
COPY apps/api/app ./app

RUN chown -R eskanban:eskanban /app

USER eskanban

CMD ["python3", "-m", "app.ingest.worker"]
