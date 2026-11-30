# Deployment (Docker Compose)

This repository can be run on a Linux server or locally with Docker Engine and the
Docker Compose v2 plugin. The deployment is provider-neutral; the hosting provider
must support running Docker Compose (or equivalent containers), persistent storage,
and inbound HTTP(S) traffic.

## Services

| Service | Image / build | Internal port | Notes |
|---|---|---:|---|
| `web` | `apps/web/Dockerfile` | 3000 | Next.js standalone production server; the only published application port |
| `api` | `apps/api/Dockerfile` | 8000 | FastAPI; not published to the host; runs Alembic migrations before Uvicorn |
| `db` | `postgres:16-bookworm` | 5432 | PostgreSQL with a named persistent volume |

The web container calls the API over the private Compose network using `API_URL=http://api:8000`.
The API and database are not directly exposed to the public internet. The database volume
survives container recreation; it is not a substitute for off-server backups.

## Local smoke test

From the repository root:

```bash
cp .env.example .env
# Generate a URL-safe password and put it in POSTGRES_PASSWORD in .env:
openssl rand -hex 32

docker compose config --quiet
docker compose build
docker compose up -d
docker compose ps
curl -fsS http://localhost:3000/
docker compose exec api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/ready').read().decode())"
```

Expected checks: `web` and `api` become healthy, the web page responds, and the API
readiness endpoint returns `{"status":"ready","database":"ok"}`.

Useful commands:

```bash
docker compose logs -f --tail=100
docker compose logs -f api
docker compose restart web
docker compose down                 # keeps the named database volume
docker compose down -v              # DESTRUCTIVE: deletes the database volume
```

Do not run `docker compose down -v` on a server with real data.

## First-time setup

1. Copy `.env.example` to `.env`; set a strong, URL-safe `POSTGRES_PASSWORD`.
2. Start the stack with `docker compose up -d --build`.
3. Wait for `api` and `web` to become healthy: `docker compose ps`.
4. Create the first agency and manager interactively (the password is prompted, not placed in shell history):

   ```bash
   docker compose exec api python -m app.cli create-agency \
     --name "Agency Name" --slug agency-slug --plan small --seats 3 \
     --manager-name "Manager Name" --manager-phone 09120000000
   ```

5. Open `http://localhost:3000/fa/login` locally, or the configured domain when a reverse proxy is installed.

## Production requirements

- Put a maintained TLS reverse proxy or the provider's HTTPS ingress in front of port 3000.
  Do not expose port 8000 or 5432 publicly. Restrict SSH and administrative access.
- Keep `.env` outside version control and protect it as a secret. Do not send it in support tickets.
- Configure automated, encrypted, off-server PostgreSQL backups and periodically test restores.
- Monitor disk space, container health, logs, database capacity, and backup success.
- Keep `ESKANBAN_INGESTION_ENABLED=false` unless the separate source-access approval gates are satisfied.
- The current Compose topology runs one API and one web container. A normal `docker compose up -d`
  replacement can briefly interrupt requests; this package does **not** promise zero downtime.
- The API entrypoint runs `alembic upgrade head` at container startup. This is suitable for the
  current single-API-container setup. Before multiple API replicas or blue/green deployments,
  move migrations to a single, explicit pre-deploy job and ensure migrations are backward-compatible.

## Hosting-provider checks before production

Confirm that the selected plan supports Docker Compose (or equivalent), persistent volumes,
custom domains and TLS, inbound ports or an HTTPS proxy, SSH/console access, sufficient RAM/CPU,
backups, and a way to run deployment commands. If it only supports a single container or
restarts containers in place, the deployment and availability design must be adjusted.
