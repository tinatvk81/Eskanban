# Docker package — local verification

This document is the acceptance checklist for the first deployment package. It does not
cover CI/CD; that is intentionally a separate follow-up package after this one is tested.

## Requirements

- Docker Engine with the Compose v2 plugin (`docker compose version`).
- At least 2 GB RAM available to Docker for a practical first build and local run.
- Free local TCP port 3000.

## Run

```bash
cp .env.example .env
openssl rand -hex 32
# Put the generated value in POSTGRES_PASSWORD in .env.
docker compose config --quiet
docker compose build
docker compose up -d
docker compose ps
```

Wait until `db`, `api`, and `web` report healthy. Then run:

```bash
curl -i http://localhost:3000/
docker compose exec api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/ready').read().decode())"
docker compose logs --tail=100 api web db
```

Open `http://localhost:3000/fa/login`. The first database schema is applied automatically
by the API container before it starts accepting traffic.

## Send back these results

- Output of `docker compose ps`.
- HTTP status from `curl -i http://localhost:3000/`.
- Output of the API readiness command.
- Any relevant error from `docker compose logs --tail=150 api web db`.

Do not send `.env`, passwords, tokens, database dumps, or private keys.

## Cleanup

```bash
docker compose down
```

This keeps the database volume. `docker compose down -v` deletes it and must not be used
if you want to preserve local test data.
