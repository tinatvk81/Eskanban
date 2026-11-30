# Eskanban (اسکان‌بان)

Multi-tenant SaaS for real estate agencies: property files, client matching,
deal pipeline, commission accounting, new-listing intake and mini agency websites.

> Status: **Phase 2 – Files MVP (in progress) with F7 listing-ingestion groundwork (no source is enabled yet)**. See [docs/roadmap.md](docs/roadmap.md).

## Repository layout

| Path | Purpose |
|---|---|
| `apps/web` | Next.js (TypeScript) frontend |
| `apps/api` | FastAPI (Python) backend |
| `apps/scraper` | Python scraper / ingestion workers |
| `apps/agents` | Reserved for future AI / agent services |
| `packages/shared` | Shared contracts (API schemas, design tokens) |
| `infra` | Provider-neutral Docker Compose deployment |
| `docs` | Roadmap, context, design system and sources |

## Deployment

The Docker Compose setup and local verification steps are documented in [infra/README.md](infra/README.md) and [docs/docker-local-test.md](docs/docker-local-test.md). CI/CD deployment automation is intentionally a separate follow-up package.

## Getting started

```bash
git config core.hooksPath .githooks   # enable commit-msg / pre-commit hooks (once per clone)
# or: make hooks (if make is installed)
```

Start every working session with [docs/context/project-context.md](docs/context/project-context.md).
Commits follow [Conventional Commits](https://www.conventionalcommits.org/); see `.claude/rules/git-workflow.md` for the commit format and workflow. Use `scripts/ship.sh` to review and ship changes after owner approval.
