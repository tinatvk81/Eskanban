# syntax=docker/dockerfile:1
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN groupadd --system --gid 10001 eskanban \
    && useradd --system --uid 10001 --gid eskanban --home-dir /app eskanban

COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir --retries 10 --timeout 180 -r requirements.txt

COPY alembic.ini ./alembic.ini
COPY alembic ./alembic
COPY app ./app
COPY docker/entrypoint.sh /usr/local/bin/eskanban-api-entrypoint
RUN chmod 0755 /usr/local/bin/eskanban-api-entrypoint \
    && chown -R eskanban:eskanban /app

USER eskanban
EXPOSE 8000

ENTRYPOINT ["eskanban-api-entrypoint"]
