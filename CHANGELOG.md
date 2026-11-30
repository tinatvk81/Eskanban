# Changelog

All notable changes are documented here. Format: [Keep a Changelog](https://keepachangelog.com/), versioning: [SemVer](https://semver.org/).

## [Unreleased]

### F7 Sheypoor parser — first offline slice
- Added a standard-library, network-free Sheypoor HTML parser for public category links and detail-page JSON-LD/breadcrumbs.
- Rejects short-term accommodation categories; keeps ambiguous seller classification as `unknown`; does not infer built area from an ambiguous villa/garden `floorSize`.
- Added focused synthetic parser tests. At that point discovery/fetch, rate limiting and robots enforcement were not implemented yet; they were added in the transport slice below. Sheypoor stays `planned`.

### F7 extraction contract expansion
- Expanded `NormalizedListing` and `source_listings` to cover source-derived Property attributes, raw/normalized location, seller classification, price status and deal terms.
- Added append-only `source_listing_field_evidence` for field-level provenance and conflict detection; no page HTML, full descriptions or images are stored.
- Made `Property.is_corner` and `Property.ownership_dang` nullable so unknown values remain unknown instead of being stored as false or six-dang.
- Expanded listing API output and conversion prefill to include all extracted Property fields.
- Distinguished absent fields from explicitly empty fields during refresh; zero is no longer treated as a real advertised price.
- Enforced existing controlled vocabularies in the mapper and corrected the offline Divar fixture.
- Recorded connector priority: Sheypoor first, Divar second; Sheypoor public-page commercial crawling is owner-approved subject to robots rules and no evasion.

### Added
- Repository foundation: docs, ADRs, roadmap, git hooks.
- Pull request template and `scripts/ship.sh` (review, accept, commit, push).
- Walking skeleton: Next.js web app and FastAPI api with health checks, themes, RTL i18n and CI.
- Database layer, Alembic migrations, agencies and users, tenant isolation with tests.
- Mobile-number login, revocable sessions, team management endpoints and operator CLI.
- Web login, forced password change and dashboard pages (cookie-based sessions through the web server).
- Property files backend: data model, filters, visibility, history, favorites, geography data and vocabularies.
- Document dimensions for property files (migration 0004): official/informal document types, deed scope, ownership kind (freehold/waqf), divided flag and dang filters.
- Web: property files list page with search, filters, sorting and pagination (server-rendered through the web server).


### Sheypoor connector transport slice — 2026-11-26

- Added a robots.txt-gated public category/detail fetcher with a 10-detail cap and 2-second minimum delay.
- Stops on HTTP 403/429, rejects query URLs and unexpected redirects, and does not retry or evade blocks.
- Registered Sheypoor connector while retaining the `planned` source status.
- Fixed explicit `observed_fields` propagation so absent source fields are preserved on refresh.
- Added offline fake-transport coverage; no live crawl was run.

### Added — 2026-11-26
- Added an offline, database-backed Sheypoor ingestion-cycle test covering fake fetch, parser, mapper, evidence persistence, and `SourceListing` upsert without creating `listing_inbox` records.
- Documented that the integration test does not enable Sheypoor or constitute live-site acceptance.

### F7 ingestion lifecycle — 2026-11-26
- Added explicit `OutOfScopeListing` observations so a known listing that changes to an excluded category can be marked Gone without treating unknown pages or partial category absence as Gone.
- Recorded `listings_marked_gone` in ingestion-run history.
- Added 90-day Gone cleanup service and `python -m app.cli purge-gone` with safe dry-run default; actual deletion requires `--execute` (manual/scheduler-ready; no schedule enabled). Inbox and Evidence rows cascade on purge; converted Property records remain.
- Added offline parser/connector/runner and PostgreSQL lifecycle/retention/CLI tests.

### F7 S2.6 and verification — 2026-11-26
- Listings page shows a Manager-only ingestion status panel (latest run per source: status, times, counters) backed by `GET /api/v1/ingestion/status`; Advisors never request it.
- Fixed two stale tests that assumed an unknown dang equals six-dang (unknown is `NULL` since migration 0008 and never matches dang filters).
- Fixed 34 `ruff check` errors (line length, import order, unused import) so CI lint passes.
