# Roadmap

Phases are ordered by dependency, not dates. A phase is done only when its exit criteria are met.

## Progress
| Phase | State |
|---|---|
| 0 Foundation | Done, except the Runflare staging environment (needs the owner's account) |
| 1 Platform skeleton | Built and tested locally: tenants, roles, auth, app shell, i18n, themes, CI definition. Open: first CI run on GitHub, staging deploy, branch-protection ruleset |
| 2 Files (MVP) | Backend APIs and tests exist. Frontend list, filters, detail, history and property actions are implemented. Create form done (manually browser-verified 2026-11-21). Edit page and its edit link are implemented with unit tests (2026-11-21); manual browser verification of the edit flow and version-conflict scenario is pending. Dashboard statistics integration, user-management UI, attachments, and integration/authorization verification remain. Owner-contact privacy remediation is implemented; full Backend suite (2026-11-21): 305 passed, 1 xfailed, 0 failed. Latest documented full Frontend regression (2026-11-21, before Slice 5): 21 files, 220 tests passed; typecheck passed. Slice 5 added edit-page tests; a full-suite result for that slice has not been independently recorded here. |
| 3–7 | Not started |

## Phase 0 — Foundation
- Repo, docs, hooks, changelog (this commit set).
- Runflare project created; PostgreSQL and Redis provisioned (staging).
- Package/tooling choices for web and api recorded.
- **Exit:** clean clone → `make hooks` works; a bad commit message is rejected; staging environment reachable.

## Phase 1 — Platform skeleton
- Auth, agencies (tenants), roles (Manager/Advisor), private workspaces.
- App shell: RTL layout, i18n layer, light/dark themes from design tokens.
- CI: lint + tests per app; auto-deploy staging from `master`.
- **Exit:** two agencies cannot see each other's data (automated test); advisor cannot see another advisor's items.

## Phase 2 — MVP: Files module
- Property file CRUD (sale, rent, mortgage, pre-purchase), photos/attachments.
- Fast filtering, saved filters, search; status lifecycle; contract-expiry tracking; activity log.
- Open question: import from legacy EXE data.
- **Exit:** the owner's father's agency can run daily file work on it; list pages load in seconds on old hardware.

## Phase 3 — Clients and matching
- Client requests, Property–Client Matching with ranked results.
- **Exit:** a client request returns relevant files from the advisor's workspace.

## Phase 4 — Deals and accounting
- Deal pipeline stages; commission dashboard; licence-related cost tracking.
- **Exit:** a deal moves through stages and its commission is computed and reported.

## Phase 5 — New listings and lead routing
- Scraper workers and queue; deduplication; advisors opt into province/city/regions and see only those.
- Divar (decided 2026-11-21; ingestion rules superseded by F7 on 2026-11-22): start with "add from link" (advisor pastes a Divar ad link, we store the source link and fields); request official Divar partner access in parallel; no automated scraping before a per-source ToS/legal review.
- **Exit:** new listings from approved sources reach matching advisors automatically.

## Phase 6 — Websites, plans, white-label
- Public advisor and agency pages; per-seat plans and billing; white-label on top plan.

## Phase 7 — AI / agents (future)
- Deduplication, matching assistants, data-quality helpers in `apps/agents`.

## Risks
| Risk | Mitigation |
|---|---|
| Scraping external sites may breach their terms or local rules | Legal/ToS review per source before Phase 5; prefer official feeds or partnerships |
| Playwright needs browser binaries not native on the host | Re-evaluate whether the deployment platform needs Docker at Phase 5 |
| Tenant data leakage | Isolation tests from Phase 1; row-level security |
| Low adoption by less tech-savvy agents | Familiar wording, large targets, test with real agents each phase |

## Phase 2 — Verification findings

### Security and access-control review

| Finding | State | Notes |
|---|---|---|
| Property serialization exposes owner contact fields to shared advisors | Remediated; tests passed | A dedicated `can_view_owner_contact` policy now allows Managers and the file-owning Advisor to see `owner_name` and `owner_phone`. Shared Advisors receive `null` for both fields in list and detail responses. |
| Property history exposes owner contact changes to shared advisors | Remediated; tests passed | History responses omit `owner_name` and `owner_phone` from `changes` for shared Advisors. Filtering is applied to a response copy; persisted JSONB remains unchanged. |
| Similar-property search may reveal indirect information about inaccessible files | Discovered / Deferred | Potential information side-channel. Requires a separate product/security decision; no implementation change approved. |

### Test execution status

| Item | State | Notes |
|---|---|---|
| Focused property API tests | Passed | `tests/test_properties_api.py`: 23 passed, 0 failed in 4.21s, using the isolated database `eskanban_test_run_20261119`. Covers Manager, file-owning Advisor, and shared Advisor contact visibility, history masking, and persisted JSONB immutability. |
| Tenant aggregate query review | Reviewed; no unsafe production shape found | `apps/api/app/services/properties.py`: statistics aggregates explicitly use `.select_from(Property)` and an agency condition. `apps/api/app/services/agencies.py`: user counts explicitly use `.select_from(User)`. The known unsafe shape remains covered by the strict xfail test. |
| Full backend test suite | Passed with one expected failure | `pytest -q`: 305 passed, 1 xfailed, 0 failed in 24.87s (re-run 2026-11-21; previously 304 passed) using the isolated database `eskanban_test_run_20261119`. The xfail documents the unsafe `COUNT FILTER` shape without an explicit `FROM`; it remains intentionally excluded from safe query shapes. |
| Test database configuration | Confirmed | `tests/conftest.py` reads `ESKANBAN_TEST_DATABASE_URL` from the process environment. The successful run explicitly targeted the isolated test database; do not use a development or valuable database. |
| PostgreSQL readiness | Confirmed | Local PostgreSQL 18 is available on port 5432. CI currently uses PostgreSQL 16; local/CI version parity remains to be checked. |
| Starlette TestClient / httpx deprecation warning | Non-blocking | The successful run reports a deprecation warning recommending `httpx2`. Track separately; it did not cause test failures. |

### Verification follow-up

- Continue using a dedicated isolated database for local test runs. The test fixture downgrades the target database to `base` at session teardown.
- Tenant query-shape review completed: the known unsafe `COUNT FILTER` shape remains documented as a strict xfail. Production searches found no matching unsafe aggregate query. Property statistics use `.select_from(Property)` and an explicit `Property.agency_id == actor.agency_id` condition; agency user counts use `.select_from(User)`. No production code change was needed.
- Similar Search remains separately deferred pending a product/security decision.
- Frontend detail, history and property-action components/routes exist and are wired into the detail page. Their integration, failure handling and role-based behavior still require verification, especially owner-contact visibility and Manager-only actions. Backend authorization and response masking remain the security enforcement boundary.
- Backend re-run (2026-11-21, isolated DB `eskanban_test_run_20261119`): `pytest -q` gave 305 passed, 1 xfailed, 0 failed (24.87s). The new test `test_reassign_rejects_cross_agency_advisor` passed: a Manager reassigning a file to an Advisor of another agency gets `404 user_not_found` and ownership is unchanged. It closes an API coverage gap; no Tenant Isolation defect was observed.
- The single xfail is `test_unsafe_shapes_are_documented[count filter without select_from]` (strict, intentional). A production grep for `func.count` / `select_from` found no unsafe shape in `app/`.
- Frontend re-run (2026-11-21): 14 files, 105 tests passed; `npm --prefix apps/web run typecheck` passed.
- Frontend after F2.1a (2026-11-21): 15 files, 150 tests passed (new `src/lib/propertyCreate.test.ts`: 45 tests); typecheck passed.
- Frontend after F2.3/F2.4 (2026-11-21): 19 files, 216 tests passed (new: `propertyForm.test.ts` 29, `PropertyForm.test.tsx` 19, `api/properties/route.test.ts` 10, `files/new/page.test.tsx` 8); typecheck passed; `next build` passed before the pruning fix (re-run pending). Form fix (2026-11-21): fields that do not belong to the deal type are cleared before validation, and the error summary names the failing fields.
- Frontend after F4 (2026-11-22): 28 files, 293 tests passed; typecheck passed; `next build` passed (the pending re-run noted above is done). Manual browser verification of the Dashboard is pending.
- Update this section as further findings are verified, remediated, and tested.


## Phase 2 — Backend/Frontend parity and implementation plan (2026-11-19)

This inventory reflects the inspected Backend routes, Frontend routes/components, and the detail-page integration. "Implemented" means the relevant code exists; it does not imply that integration, end-to-end, or role-based verification is complete.

| Capability | Backend | Frontend | Current state |
|---|---|---|---|
| List, filters and pagination | `GET /properties` | `[locale]/files/page.tsx`, filter/table/pagination components | Implemented |
| Detail | `GET /properties/{id}` | `[locale]/files/[id]/page.tsx`, `PropertyDetail.tsx` | Implemented; integration and UX verification pending |
| History | `GET /properties/{id}/history` | `PropertyHistory.tsx`, loaded by the detail page | Implemented; integration, failure-state and privacy verification pending |
| Property actions | Status, favorite, share, reassign and soft-delete endpoints | `PropertyActions.tsx` and BFF route `api/properties/[id]/[action]` | Implemented; integration and authorization verification pending |
| Create file | `POST /properties` | No create form/route identified in the inspected Frontend inventory | Frontend gap |
| Edit file | `PUT /properties/{id}` with version check | No edit form/route identified in the inspected Frontend inventory | Frontend gap |
| Statistics | `GET /properties/stats` | Not currently consumed by the Dashboard | Frontend integration gap |
| Similar-property search | `GET /properties/similar` exists | No Frontend integration identified | Deferred for security review; do not implement or expose |
| User management | `users.py`: list, create, deactivate and reset password | No user-management page identified | Frontend gap |
| Geography | `reference.py` | `api/geo/` route handlers and city autocomplete | Implemented; retain integration coverage |
| Photos and attachments | No model, route, migration or storage implementation identified | None identified | Not implemented |

### Coordinated implementation order

Each feature must be completed as a Backend + Frontend + tests + documentation slice. Do not complete all Backend work first and postpone the Frontend.

1. **F1 — Verify Detail, History and Actions.** The routes and components already exist. Verify API response compatibility, loading/error states, refresh behavior, BFF behavior, role-based access and owner-contact privacy. Add missing integration and authorization tests. Do not rewrite existing functionality without evidence of a defect.
2. **F2 — Create property form.** Build the Frontend form against the existing create API, including validation, geography/reference data, Manager assignment rules and successful navigation/feedback. Add Backend/Frontend tests as needed.
3. **F3 — Edit property form.** Connect the existing update API, include the required `version`, and handle stale-version conflicts without silently overwriting another user's changes.
4. **F4 — Dashboard statistics.** Connect the existing statistics endpoint to the Dashboard and verify tenant scoping, role behavior, loading and error states.
5. **F7 — Listing ingestion (Sheypoor first, Divar second; Mashhad).** Inserted ahead of F5 by owner decision on 2026-11-22; connector order confirmed 2026-11-26. See the F7 section and `docs/listing-sources.md`.
6. **F5 — User management.** Build the Manager-facing UI for the existing user-management APIs and verify seat limits, active-user selection, deactivation and password-reset behavior.
7. **F6 — Photos and attachments.** First define authorization, storage, upload/download constraints and lifecycle; then implement Backend and Frontend together. Do not assume a storage design before review.

### Security and scope constraints

- Owner contact fields (`owner_name`, `owner_phone`) are visible only to a Manager or the Advisor assigned to the property file. A shared Advisor who is not the file owner must not receive these fields. `owner_user_id` identifies the Advisor responsible for the agency file; it is not the real-world property owner.
- A Manager may create a file for an active Advisor or reassign a file. An Advisor may create files only for themselves.
- Backend authorization and response filtering are the security boundary; hiding a Frontend control is not sufficient.
- Similar Search remains deferred because it may create an information side-channel. Its existing Backend route and tests do not authorize Frontend exposure or further development. Revisit only after a separate security/product decision.
- `apps/web/web.rar` is untracked and must remain excluded from commits.
- The web package has no `lint` script. Current CI checks are typecheck, tests and production build; do not describe lint as an active web CI check.

### Verification notes

- Frontend unit tests previously passed: 11 test files, 58 tests; `npm run typecheck` passed.
- Frontend verification after F1 action-route tests: `npm test` passed with 12 test files and 68 tests; `npm run typecheck` passed. This is historical evidence.
- Latest Frontend verification (2026-11-21): focused `page.test.tsx` passed (10 tests); full `npm --prefix apps/web test` passed (14 files, 105 tests); `npm --prefix apps/web run typecheck` passed; `git diff --check` passed.
- The latest Frontend suite includes 23 component tests in `f1.components.test.tsx` and 10 server-page tests in `[locale]/files/[id]/page.test.tsx`.
- The page tests cover authentication redirects, forced password-change redirect, Manager/Advisor branching for agency-user loading, active-advisor filtering, detail/history rendering, history failure and empty states, property API 401/404/503 handling, and current-user API unavailability.
- These page tests mock the child components and API/session dependencies. They verify page orchestration and passed props, not browser rendering of the real child components or live API integration.
- `git diff --check` passed after the test addition.
- Vite emitted a non-blocking warning about ESM syntax in `vitest.config.ts` under `configLoader: 'native'`. No configuration change was made because all tests passed.
- Backend suite previously passed: 304 passed, 1 xfailed, 0 failed, using the isolated database `eskanban_test_run_20261119`.
- These results are not evidence of complete end-to-end or browser integration coverage.
- The property action BFF route now has direct route tests in `apps/web/src/app/api/properties/[id]/[action]/route.test.ts`: 10 passed. Coverage includes CSRF rejection, missing origin, malformed JSON, invalid IDs/actions/bodies, missing session, validated forwarding, backend errors and 204 responses.
- Before running the production build, check whether a development server is active to avoid `.next` directory conflicts.
- Keep local tests pointed at a dedicated isolated test database. Never point the test fixture at a development or valuable database; the fixture downgrades its target database during teardown.
- Local PostgreSQL 18 and CI PostgreSQL 16 parity remains to be checked.
- The existing Starlette TestClient/httpx deprecation warning is non-blocking and should be handled separately after compatibility review.

Update this section after each feature slice with the actual files changed, tests run, results, unresolved risks and the next handoff.

## Documentation maintenance

- The former numbered decision-record workflow is retired and will not be continued or replaced.
- Preserve practical rules and constraints in `.claude/rules/` and `docs/context/project-context.md`.
- Keep implementation progress, verification results, risks, and pending decisions in this Roadmap. Update the existing project context when enduring product or technical rules change.

---

## Execution Checklist — Operational Workflow

This section is the central execution checklist. Use it to decide what to work on next.
The existing phase descriptions, verification findings, security constraints and historical
test results above remain part of the project record.

### Status definitions

| Status | Meaning |
|---|---|
| `[ ]` | Not started |
| `[~]` | In progress |
| `[x]` | Implemented and acceptance criteria verified with evidence |
| `[!]` | Blocked or a defect needs investigation |
| `[-]` | Intentionally deferred |

Do not mark a task `[x]` merely because code exists. Verify its acceptance criteria and
record the actual test evidence first.

### Working agreement

1. Start each session by checking the current branch and `git status`.
2. Read this checklist and the latest Session Handoff.
3. Inspect only the relevant implementation, API contract and tests for the current task.
4. Implement one coordinated Backend + Frontend + tests + documentation slice.
5. Run focused tests first; run integration and regression tests at the appropriate milestones.
6. Record findings, decisions, changed files, test commands/results and remaining risks here.
7. Preserve unrelated user changes. Never reset, clean, overwrite or commit unrelated files.
8. Do not commit, push, merge or change branches without explicit approval.

### Test strategy

- **Feature tests:** Run the smallest relevant test group while implementing a feature.
- **Integration tests:** Verify the interaction between Backend endpoints, Frontend BFF/routes
  and UI behavior at integration boundaries.
- **Full regression:** Run the complete Backend and Frontend test suites at the end of a
  meaningful phase or before a release/merge.
- Test commands, environment requirements and the test-file index belong in `docs/testing.md`.
- Do not rely on historical test counts as proof that the current checkout passes.
- Never run tests against a development or valuable database. The Backend test fixture can
  downgrade its configured target database during teardown.

### Phase 2 — Files MVP execution checklist

#### F1 — Detail, History and Actions verification

Goal: verify the existing implementation end-to-end before adding new Files functionality.

**Backend**
- [x] Detail serialization and owner-contact authorization reviewed.
- [x] History response filtering reviewed; persisted JSONB remains unchanged.
- [x] Property action authorization reviewed.
- [x] Focused property API tests passed (historical evidence: 23 passed).
- [x] Full Backend suite passed (2026-11-21: 305 passed, 1 xfailed).
- API areas:
  - `GET /properties/{id}`
  - `GET /properties/{id}/history`
  - Existing status, favorite, share, reassign and delete actions.

**Frontend**
- [x] Detail page and component exist.
- [x] History component exists.
- [x] Property actions component exists.
- [x] Property action BFF route has direct route tests (historical evidence: 10 passed).
- [x] Direct component test suite exists for `PropertyDetail`, `PropertyHistory` and `PropertyActions` (`f1.components.test.tsx`: 23 tests passed in the latest full Frontend run).
- [x] Verify role-dependent UI behavior. Component tests cover Advisor without edit permission (favorite only), Manager actions, Advisor with edit permission (status only, no manager-only actions) and Manager without `canEdit`; page tests cover Manager/Advisor data-loading branches (2026-11-21).
- [x] Verify detail-page authentication, unavailable, property API error, unavailable-history and empty-history states at the server-page orchestration boundary (`page.test.tsx`: 10 tests passed).
- [x] Verify Favorite success, Network failure, busy state, 401 login redirect, and successful delete navigation (`f1.components.test.tsx`).
- [x] Verify Status, Share and Reassign request payloads (`f1.components.test.tsx`).
- [x] Complete action outcome coverage: success + `router.refresh` assertions for Status, Share and Reassign; non-401 HTTP failure without refresh; delete cancel and delete failure; null deal date for non-closed status; disabled submit when status or advisor is unchanged (2026-11-21, `f1.components.test.tsx`).
- [x] Verify owner-contact privacy in Backend Detail and List responses for Manager, assigned Advisor and shared non-assigned Advisor (`test_sharing_flow_over_http`).
- [x] Verify History response filtering for shared non-assigned Advisors and confirm filtering does not mutate persisted JSONB audit data (`test_shared_advisor_history_hides_owner_contacts_without_mutating_storage`).
- [x] Verify page-level orchestration of detail/history loading and Manager-only user-data loading (`page.test.tsx`: 10 tests passed). The test does not explicitly assert vocab propagation. API/session dependencies and child components are mocked; this is not browser E2E or live Backend integration.

**Relevant implementation**
- Backend:
  - `apps/api/app/api/v1/properties.py`
  - `apps/api/app/services/properties.py`
  - `apps/api/app/schemas/properties.py`
- Frontend:
  - `apps/web/src/app/[locale]/files/[id]/page.tsx`
  - `apps/web/src/components/PropertyDetail.tsx`
  - `apps/web/src/components/PropertyHistory.tsx`
  - `apps/web/src/components/PropertyActions.tsx`
  - `apps/web/src/app/api/properties/[id]/[action]/route.ts`
- Tests:
  - `apps/api/tests/test_properties_api.py`
  - `apps/api/tests/test_property_service.py`
  - `apps/web/src/app/api/properties/[id]/[action]/route.test.ts`
  - `apps/web/src/lib/propertyActions.test.ts`
  - `apps/web/src/lib/propertyDetail.test.ts`
  - Add component/page tests in the matching Frontend directories.

**Acceptance criteria**
- Backend remains the enforcement boundary for authorization and owner-contact privacy.
- Shared Advisors who are not assigned never receive owner contact values.
- Manager-only actions are unavailable to Advisors in the UI and rejected by Backend.
- Detail and history states are understandable and do not silently hide failures.
- Successful actions update or navigate to the correct state.
- Relevant component/page integration tests pass.

**Current state:** `[x]` verified at Backend API, BFF route, component and mocked-page level (2026-11-21). Backend owner-contact authorization and response filtering are covered by existing API tests for Detail, List and History, including a check that response filtering does not mutate persisted audit data. Frontend component tests (23), BFF route tests and mocked server-page orchestration tests (10) have passed in the latest recorded Frontend run. Not covered and tracked as an open risk: browser E2E and live Frontend-to-Backend integration. The current Frontend tests are not browser E2E tests. The Backend full suite was re-run on 2026-11-21 (305 passed, 1 xfailed); older counts elsewhere in this file are historical.

#### F2 — Create property form

- [x] Inspect and document the current create API schema and validation rules. Evidence (2026-11-21): `apps/api/app/schemas/properties.py` — `PropertyCreate` extends `PropertyFields`; only `deal_type` and `city_id` are required; money fields are whole-Toman integers (0..10^13); areas are decimals with at most 2 places; `build_year` is a Jalali year (1200..1600); dates are Gregorian; controlled lists are validated against `app/domain/vocab.py`.
- [x] Confirm Manager/Advisor ownership rules and geography/reference-data contract. Evidence (2026-11-21): `svc.create_property` — an Advisor passing another `owner_user_id` gets Forbidden; a Manager may target an existing active user, otherwise UserNotFound; the city is resolved from `city_id`; `district` is free text (max 80) suggested by `/api/geo/districts`. Existing API tests cover these rules in `test_properties_api.py`. No Jalali date library exists in `apps/web`, so the first form uses Gregorian `type="date"` inputs.
- [x] Implement the Frontend create form and its BFF/API interaction. Done (2026-11-21, code + tests + build): validator `propertyCreate.ts`, BFF route `POST /api/properties`, payload builder `propertyForm.ts`, form component `PropertyForm.tsx`, page `[locale]/files/new/page.tsx`, "New file" button on the files list, fa/en messages. Price and date fields depend on the deal type to match `_apply_deal_rules`. `npm --prefix apps/web run build` succeeded and lists `/[locale]/files/new`. Manual browser check (2026-11-21, reported by the owner): a city was picked from the real `CityAutocomplete` list, the hidden `city` input held its id, and the file was created against the running Backend. This is a manual check, not automated E2E.
- [x] Handle field validation, API errors, loading and successful navigation/feedback. Evidence (2026-11-21, component level): `PropertyForm.test.tsx` (17 tests) covers required-field errors, invalid values, auto-open of a section with an error, 401 to login, 403, generic 422 message, network failure with retry, double-submit guard and navigation to the new file. Also verified manually in a real browser on 2026-11-21 (see the implementation item above).
- [x] Add Backend tests only for uncovered behavior or discovered defects. Closed 2026-11-21 by the owner's decision: no uncovered Backend behavior or defect was recorded during F2; create behavior is covered by existing tests in `apps/api/tests/test_properties_api.py`.
- [x] Add Frontend form and route tests. Evidence (2026-11-21): `propertyForm.test.ts` (29), `PropertyForm.test.tsx` (19), BFF `api/properties/route.test.ts` (10), page `files/new/page.test.tsx` (8); all pass. `CityAutocomplete` is mocked in these tests; its real behavior is covered by `CityAutocomplete.select.test.tsx` (2 tests, no mock) and `PropertyForm.integration.test.tsx` (2 tests, real component), plus the manual browser check.
- [x] Update this checklist with exact changed paths and test evidence. Evidence (2026-11-21): added `apps/web/src/components/CityAutocomplete.select.test.tsx` and `apps/web/src/components/PropertyForm.integration.test.tsx`; the form fix is in `apps/web/src/components/PropertyForm.tsx` and `PropertyForm.test.tsx`. Full Frontend run: 21 files, 220 tests passed; `npm --prefix apps/web run typecheck` passed.

API: `POST /properties`

Acceptance criteria:
- Advisor-created files belong to that Advisor.
- Manager can create a file for an active Advisor.
- Invalid data is reported clearly.
- Successful creation navigates to or displays the new file.
- Backend authorization and validation are tested.

#### F3 — Edit property form

- [x] Inspect the current update API, schema and version-conflict behavior.
- [x] Implement the Frontend edit page and its edit-link integration. Evidence: Slice 5 implementation in commit `b208700` (2026-11-21).
- [x] Include the required `version` value in the update flow.
- [x] Handle stale-version conflicts with a reload path; no silent last-write-wins overwrite is introduced.
- [x] Add unit tests for the edit page and edit-link behavior. Evidence: `b208700` includes the edit-page test and edit-link test.
- [x] Record implementation and test evidence in this checklist. Manual browser verification of the edit flow and version-conflict scenario remains pending.

API: `PUT /properties/{id}`

Acceptance criteria:
- Only authorized users can edit the file.
- The current version is sent with the update.
- A stale version produces a clear conflict state.
- No silent last-write-wins overwrite is introduced.

#### F4 — Dashboard statistics

- [x] Inspect the existing statistics response and Dashboard structure. Evidence: the endpoint returns seven fields; the Dashboard is a Server Component and does not currently consume the statistics endpoint.
- [x] Inspect the existing service-level visibility rules and available role/tenant tests. Evidence: `_visible_filter(actor)` scopes Manager and Advisor results; statistics are restricted to the current agency, active records and non-deleted records. Existing service tests cover Manager and Advisor visibility; the API test covers Manager tenant separation.
- [x] Connect the existing statistics API to the Dashboard. Evidence (2026-11-22): `page.tsx` calls `GET /api/v1/properties/stats` with the session token and the focused test asserts the call; Backend remains the tenant and role boundary.
- [x] Implement server-rendered empty and error states. A separate client loading state is unnecessary for the Server Component implementation. Evidence (2026-11-22): tests cover zero values with the empty message, 401 redirect to login, 503 unavailable and generic error states.
- [x] Add Frontend tests for Dashboard statistics. Focused run (2026-11-22): 12 passed, 0 failed; full Frontend suite: 28 files, 293 tests passed.

**Inspection findings (2026-11-21):**
- Response fields: `total_active`, `by_deal_type`, `new_this_week`, `urgent`, `contracts_overdue`, `contracts_ending_7_days`, `contracts_ending_30_days`.
- Deal-type keys: `sale`, `presale`, `rent`, `mortgage`.
- Manager visibility includes active, non-deleted properties belonging to the current agency.
- Advisor visibility includes the Advisor's own properties and properties shared with the agency.
- The Dashboard does not yet consume this endpoint. The proposed integration is to call `getSessionToken()` and `apiFetch()` from the existing Dashboard Server Component; no additional BFF route is currently indicated.
- These findings document existing Backend behavior; they do not mean the Dashboard integration or its Frontend tests are complete.

**Implementation handoff (2026-11-21, historical; superseded by the 2026-11-22 results below):**

- F4 Frontend implementation has been added to the Dashboard Server Component.
- Added the `PropertyStats` frontend type, Persian and English translation keys, Dashboard statistics cards, deal-type breakdown, responsive styles, and focused Dashboard tests.
- The statistics request uses `GET /api/v1/properties/stats` with the current session token. The existing Backend remains responsible for agency and role visibility.
- The agency information and files link remain available when statistics retrieval fails.
- `git diff --check` reported no whitespace errors in the implementation attempt.
- Focused Dashboard test result: **10 passed, 2 failed (12 total)**. Both failures are assertions expecting English digits (`25` and `10`) while the Persian locale formats numbers using `Intl.NumberFormat("fa-IR")`. The test expectations need to match the locale-formatted output, or the test should assert the intended localized rendering.
- Frontend typecheck result: **failed**. `apps/web/src/app/[locale]/dashboard/page.tsx`, line 132: `TS2339`, because `statsResult.data` is accessed while TypeScript still sees the `ApiResult<PropertyStats>` union. Narrow the result using its `ok` discriminant before accessing `data`.
- (Historical, 2026-11-21) No full Frontend suite or production build had been run at that time; see the 2026-11-22 results below.
- (Historical, 2026-11-21) Superseded: fixes were applied and rerun on 2026-11-22.
- The current implementation changes and the new Dashboard test file are still uncommitted. Preserve them when resuming.
- Preserve the existing local changes in `docs/agent-protocol.md` and `docs/roadmap.md`, and leave `docs/roadmap.md.bak.g58` untouched.
- A working backup of the F4 implementation was previously created at `/tmp/eskanban-f4-backup-20261121-213113`.



**Verification results (2026-11-22):**

- Dashboard test fix: the two failing tests (`renders API statistics for a manager/advisor`) ran under the Persian locale but asserted the English title `Property statistics`, while the mocked messages return `آمار فایل‌های ملکی` for `fa`. One assertion in `page.test.tsx` was corrected. The digit-formatting explanation in the 2026-11-21 handoff above was not the cause: the digit assertions already use `Intl.NumberFormat("fa-IR")`.
- Focused Dashboard test: 12 passed, 0 failed.
- Full Frontend suite: 28 files, 293 tests passed; `npm --prefix apps/web run typecheck` passed (the earlier TS2339 failure is resolved).
- `npm --prefix apps/web run build` passed; `/[locale]/dashboard` is a dynamic (server-rendered) route.
- Not verified: manual browser check (fa and en, API failure, zero-value agency) and live Backend integration. The tests mock API/session dependencies and are not browser E2E. F4 stays open until the browser check is recorded.
- Backend tenant and role visibility remains the authorization boundary; no Frontend filtering was added. Backend was not re-run on 2026-11-22.

API: `GET /properties/stats`

Acceptance criteria:
- Statistics belong only to the current agency.
- Dashboard values match the API response.
- Loading and failure states are handled.
- No cross-tenant information is exposed.

#### F7 — Listing ingestion (Mashhad, all categories, owner-posted ads)

Status: design approved by the owner 2026-11-22; implementation proceeds slice by slice. Source registry and access gate: `docs/listing-sources.md` (the single list of sites; keep it in sync with `apps/api/app/domain/sources.py`).

**Owner decisions (2026-11-22):**
- Scope: Mashhad, all categories, owner-posted (personal) ads only.
- Use a source's official API when one exists (the owner will say when a source has one); otherwise crawl public pages according to the owner-approved source access decision and the site's robots rules. This supersedes the earlier Phase 5 note about no automated scraping.
- Connector priority (owner decision 2026-12-05, supersedes 2026-11-26): Divar first, then Sheypoor, then iHome and Kilid. Divar's status was flipped to `ENABLED` in `app/domain/sources.py`; the connector, parser and offline tests already existed (commit ece3f78) and were registered in `app/ingest/registry.py`. Sheypoor's own acceptance work continues in parallel and is not dropped. Update (2026-12-05): a list-valued schema.org `@type` (e.g. `["Product", "Apartment"]`) caused a `TypeError: unhashable type: 'list'` in `sheypoor.py`'s property-type lookup; fixed to handle both list and string `@type`, with regression tests added in `test_sheypoor_parser.py`. Sheypoor's status was flipped `PLANNED` -> `ENABLED` in `app/domain/sources.py` and registered in the connector registry. Sheypoor's commercial crawl is owner-approved; do not request robots-disallowed paths, bypass blocks, spoof fingerprints, rotate proxies or bypass CAPTCHA. Live tests use public ad pages and polite rate limits.
- Every discovered listing shows which source it came from (badge and link to the original ad). After conversion to a Property file, the source label is not required in the UI; `properties.source` and `properties.source_url` are stored for traceability.
- Gone listings are deleted after 90 days.
- The ingestion worker is a CLI inside `apps/api` (`app/ingest`, `python -m app.cli ingest --source <key>`), one process per source, so one failing source cannot affect the API or other sources.
- Owner decision (2026-11-22, revised): if a source's ad page shows the owner's name, phone number or address, capture and store them so conversion to a Property file pre-fills those fields; whatever the source page doesn't show, the advisor fills in by hand. (Supersedes the earlier "never store owner phone numbers or names" line.) No evasion of blocking (no fingerprint spoofing, proxy rotation or captcha bypass); a source that blocks us is disabled.

**Design (S1 plus expanded extraction contract):**
- Global table `source_listings` (not tenant-owned) stores source identity, public contact data, raw and normalized location, all source-derived physical/legal/occupancy/price/deal fields that map to the existing Property model, and listing lifecycle timestamps. Unknown values remain NULL; no Property workflow fields are copied from a source.
- `source_listing_field_evidence` is append-only and stores compact field-level observations with source section, extraction method, confidence and a conflict marker. It must not store page HTML, snapshots, images or full ad descriptions.
- The normalized contract distinguishes a field absent from a page response (preserve prior stored value) from a field explicitly observed empty (clear it). Zero is not a real advertised price; `price_status` records numeric/negotiable/undisclosed/unknown.
- Tenant table `listing_inbox` (`TenantMixin`): per-agency state `new`, `dismissed`, `converted`, plus `converted_property_id`; unique on `(agency_id, source_listing_id)`.
- `properties` gets `source` and `source_url`; creating a file from a listing writes a `property_history` entry.
- `source` is a short key validated against the code registry (not an enumerated CHECK), so adding a source needs no migration. This is the one deliberate exception to the controlled-list rule in `.claude/rules/files.md`. A `CHECK` on `source` still enforces its shape (`^[a-z0-9_]{2,30}$`), and a retired source's key is never reused or deleted from the registry, only marked `retired`, so old listings keep a valid `source` value.

**Status matrix** (one row per slice; a slice is closed only when all four columns are ticked):

| Slice | Scope | Backend | Frontend | Tests | Docs |
|---|---|---|---|---|---|
| S1 | Registry, `source_listings` + `listing_inbox`, add-from-link, listing list with source badge, convert to file, dismiss, `properties.source` | [x] | [x] | [x] | [x] |
| S2 | Shared connector contract, complete Property field mapping, field evidence, mapper, `ingest` CLI, run history, 90-day cleanup and last-run UI | [x] | [ ] | [x] | [x] |
| S3.sheypoor | Sheypoor connector (first; owner-approved public-page commercial crawl) | [ ] | [ ] | [ ] | [ ] |
| S3.divar | Divar connector (second; official API if granted, otherwise approved public-page crawl) | [ ] | [ ] | [ ] | [ ] |
| S3.ihome | iHome connector | [ ] | [ ] | [ ] | [ ] |
| S3.kilid | Kilid connector | [ ] | [ ] | [ ] | [ ] |
| S4 | Source and owner-only filters, cross-source duplicate hints | [ ] | [ ] | [ ] | [ ] |

**S2 progress (updated 2026-11-26):** S2.1 (contract + mapper), S2.2 (ingestion service), S2.3 (full-cycle tests) and S2.4 (CLI + kill switch) are complete. S2.5 now includes run history, explicit out-of-scope Gone transitions, and the 90-day purge command; focused PostgreSQL verification is pending in the owner's WSL environment. S2.6 (Frontend last-run status panel on the Listings page, Manager only) is implemented and covered by tests (see "F7 / S2.5–S2.6 verification — 2026-11-26" below). The S2 Frontend box stays open only until the manual browser check of `/fa/listings` and `/en/listings` is recorded (same rule as F4).

Further sources from `docs/listing-sources.md` get their own S3 row when the owner decides.

**Slice S1 checklist:**
- [ ] Backend: `app/domain/sources.py`, migration 0005, models, service, endpoints (`GET /listings`, `POST /listings/from-link`, `POST /listings/{id}/convert`, `POST /listings/{id}/dismiss`), cross-agency 404 and tenant isolation tests, new query shapes in `test_tenancy_statement_shapes.py`.
- [ ] Frontend: listings page with source badge and link, add-from-link form, convert and dismiss actions through BFF route handlers, fa and en messages, tests.
- [ ] Docs: this matrix, Session Handoff, test results, `docs/listing-sources.md` gate log.

Acceptance criteria:
- No source is ingested automatically until its access gate is recorded in `docs/listing-sources.md`.
- Converting a listing pre-fills every field the source page gave (owner name, phone, address included, when present); the advisor fills in anything the source didn't have.
- A failing source does not affect the main API or other sources.
- Converting a listing creates a normal Property file under the existing visibility and history rules.
- Every listing shown in the UI names its source.

#### F5 — User management

- [ ] Inspect existing user APIs, schemas, seat limits and authorization.
- [ ] Implement the Manager-facing user-management UI.
- [ ] Cover listing, creation, deactivation and password reset.
- [ ] Verify active-user selection and agency seat constraints.
- [ ] Add Frontend and integration tests.

Backend reference: `apps/api/app/api/v1/users.py`.

Acceptance criteria:
- Only authorized Managers can manage agency users.
- Seat limits and active-user constraints are enforced by Backend.
- Deactivation and password reset have clear success/failure feedback.
- Advisors cannot access Manager-only user-management operations.

#### F6 — Photos and attachments

- [-] Implementation deferred until storage and security design is approved.

Before implementation:
- [ ] Define storage provider and object lifecycle.
- [ ] Define upload/download authorization.
- [ ] Define file-size, content-type and file-count constraints.
- [ ] Define deletion, replacement and retention behavior.
- [ ] Define migration and backup implications.
- [ ] Approve the design before implementation.

Acceptance criteria:
- Backend authorization protects every upload/download/delete operation.
- Storage access does not expose private files.
- Frontend upload, progress, error and deletion states are tested.
- Storage lifecycle and operational requirements are documented.

### Deferred / restricted scope

- [-] Similar-property search: deferred because of potential information side-channel risk.
  Do not expose or extend it without a separate product/security decision.
- [-] English copy polishing and translation refinement: low priority; revisit after core
  product functionality.
- [ ] Legacy EXE data import: product decision required before Phase 2 exit.
- [ ] Runflare staging verification: requires the owner's account and environment access.
- [ ] GitHub CI first run, staging deployment and branch-protection ruleset: Phase 1 follow-up.
- [ ] PostgreSQL 18 local / PostgreSQL 16 CI parity: verify before relying on version-specific
  behavior.

### Phase exit checklist

A phase is not complete until:
- [ ] All in-scope tasks have evidence-backed status.
- [ ] Backend and Frontend behavior are aligned.
- [ ] Relevant feature and integration tests pass.
- [ ] Full regression suites pass, or remaining failures are explicitly documented and accepted.
- [ ] Security and tenant-isolation requirements are verified.
- [ ] Documentation and operational instructions are updated.
- [ ] Remaining risks and deferred work are recorded.

### Session Handoff

Update this section at the end of each work session.

**Current focus:** F4 — Dashboard statistics: implemented and verified at test and build level (2026-11-22); manual browser verification pending. F2 (Create property form) is implemented and browser-verified. F3 (Edit property form) is implemented with unit tests; manual browser verification of the edit flow and version-conflict scenario remains pending. F1 was verified at component level on 2026-11-21.

**Last recorded repository state (2026-11-21):**
- Branch: `master`; HEAD: `90f03a9` (`docs: add safe command chaining rule to agent protocol`), matching `origin/master` in the inspected Git log.
- The only reported working-tree change is the owner's local addition to `docs/agent-protocol.md`. Preserve it.
- Backend full regression (2026-11-21, isolated DB): 305 passed, 1 xfailed, 0 failed.
- Latest documented full Frontend regression before Slice 5 (2026-11-21): 21 files, 220 tests passed; `npm run typecheck` passed. Slice 5 added edit-page and edit-link tests; no independently verified full-suite count for that slice is recorded here.
- Earlier focused detail-page tests: 10 passed.
- Earlier component tests: 23 passed.
- Vite emitted the known non-blocking `configLoader: 'native'` warning. No configuration change was made.
- Existing page tests mock API/session dependencies and child components; they are not browser E2E tests or live Backend integration tests.

**Next actions:**
1. [Done 2026-11-22: the actual cause was the English title assertion under the fa locale] Fix the two Dashboard test assertions so they correctly account for Persian locale number formatting.
2. [Done 2026-11-22: typecheck passes] Narrow `ApiResult<PropertyStats>` using `ok` before accessing `statsResult.data`; rerun the focused Dashboard tests and typecheck.
3. [Done 2026-11-22: 28 files, 293 tests; typecheck and build pass] Run the complete Frontend test suite and inspect the final diff.
4. Perform manual browser verification in Persian and English, including API failure and zero-value states.
5. Record actual results and close F4 criteria only after verification. Keep Backend tenant and role visibility as the authorization boundary; do not add Frontend filtering.
6. Next phase after F4 closes: F7 — Listing ingestion (moved ahead of F5 on 2026-11-22). The shared extraction contract is approved and under implementation; connector priority is Sheypoor first, Divar second. Work in vertical slices (Backend + Frontend + tests + docs per slice); only use public pages and comply with each source's recorded access decision and robots rules. F5 (user management) follows.

**Last updated:** 2026-11-22

---

## F7 / S2.1 implementation log — 2026-11-24

**Scope:** shared connector contract and raw-to-normalized mapper only.

**Implementation present:**
- `apps/api/app/ingest/contracts.py`: `RawListing`, immutable
  `NormalizedListing`, and synchronous iterable `ListingConnector` protocol.
- `apps/api/app/ingest/mapper.py`: pure validation and normalization with no
  database or network access.
- `apps/api/tests/fixtures/ingestion/divar_listing.json`: offline Divar fixture.
- `apps/api/tests/test_ingestion_mapper.py`: mapper unit tests for fixture
  mapping, optional values, source-key validation, text limits, integer
  bounds, Persian/Arabic digits, zero values, dates and property types.
- `docs/listing-sources.md`: shared contract and global-storage rules.

**Design constraints:**
- Connector implementations only yield raw records; they do not persist data.
- Normalized data targets global `source_listings`.
- Ingestion does not create `listing_inbox` rows. Distribution remains the
  responsibility of later Lead Routing.
- No live connector, network request, source enablement, migration, CLI,
  cleanup job or Frontend status UI is included in S2.1.
- The existing manual add-from-link flow is unchanged.

**Verification — passed:**
- `python3 -m pytest -q tests/test_ingestion_mapper.py`: 29 passed.
- `ruff check app/ingest/contracts.py app/ingest/mapper.py tests/test_ingestion_mapper.py`: passed.
- `ruff format --check app/ingest/contracts.py app/ingest/mapper.py tests/test_ingestion_mapper.py`: passed.
- `git diff --check`: passed.
- One unrelated `StarletteDeprecationWarning` remains for the existing
  `starlette.testclient` / `httpx` dependency combination; no dependency
  changes were made.

**S2.1 status: COMPLETE.** The shared connector contract, pure mapper,
offline fixture, unit tests and documentation are implemented and verified.
The overall S2 matrix remains open until its remaining Backend, Frontend,
test and documentation criteria are verified.

**Next:** S2.2 — implement the global ingestion service, deduplication,
`last_seen_at` updates and Gone-state recovery, with isolated database tests.

## F7 / S2.2 implementation log — 2026-11-24

- Added `apps/api/app/ingest/service.py`: `ingest_listings(session, listings, *, now=None)` upserts into `source_listings` with `INSERT ... ON CONFLICT (source, external_id) DO UPDATE`.
- Behavior: new listing sets `first_seen_at`/`last_seen_at`; existing listing replaces content fields (source is authoritative) and refreshes `last_seen_at`, keeping `first_seen_at`; a Gone listing seen again gets `is_gone=false`, `gone_at=NULL` and is counted as `restored`.
- The service never touches `listing_inbox` and never commits (caller owns the transaction).
- Not in S2.2: marking unseen listings as Gone, run records, CLI/kill switch, cleanup (S2.4/S2.5).
- Tests: `apps/api/tests/test_ingestion_service.py` (create, update, in-batch dedup, per-source key, restore from Gone, no inbox rows, no unmapped fields).
- Note for S2.3: the `db` fixture in `tests/conftest.py` does not truncate `source_listings`, `listing_inbox` or `source_ingestion_runs`; S2.2 tests clean those tables themselves.

**S2.2 status: COMPLETE.** Verified on an isolated disposable PostgreSQL 16 (Docker, 127.0.0.1:55432): 36 passed, 1 warning in 2.01s. The F7 status matrix row for S2 stays open until S2.3–S2.6 are done.
**Next:** S2.3 — full-cycle integration test with the offline Divar fixture and an isolated database.

## F7 / S2.3 implementation log — 2026-11-24

**Scope:** full-cycle ingestion tests only (offline Divar fixture -> mapper -> `ingest_listings` -> isolated PostgreSQL). No application code changed.

**Implementation present:**
- `apps/api/tests/test_ingestion_cycle.py`: offline `FakeConnector` and `run_cycle` helper; tests for first run (stored values equal mapper output), in-place update (same row id, `first_seen_at` kept), unchanged rerun, duplicate record in one run, restore from Gone, and inbox safety (an existing `converted` inbox row stays untouched and no inbox rows are created).
- `apps/api/tests/conftest.py`: new `ingestion_clean` fixture (truncates `listing_inbox`, `source_ingestion_runs`, `source_listings` before and after a test). Existing fixtures are unchanged.

**Verification — passed:** `pytest tests/test_ingestion_cycle.py tests/test_ingestion_service.py`: 13 passed, 1 warning in 2.72s on a disposable PostgreSQL 16 (Docker, 127.0.0.1:55432; not a development database).

**S2.3 status: COMPLETE.** The F7 status matrix row for S2 stays open until S2.4–S2.6 are done.
**Next:** S2.4 — `ingest` CLI with the `ESKANBAN_INGESTION_ENABLED` kill switch.

## F7 / S2.4 implementation log — 2026-11-25

**Scope:** `ingest` CLI, global kill switch and the ENABLED-source gate. No live connector is added and no source is enabled.

**Implementation present:**
- `apps/api/app/ingest/registry.py`: `CONNECTORS` (source key -> connector factory); empty in production code until slice S3.
- `apps/api/app/ingest/runner.py`: `run_source(session, source_key)`. Gates in order: `ESKANBAN_INGESTION_ENABLED`, source known and `ENABLED` in `app/domain/sources.py`, connector registered. Every record is fetched and mapped before the first database write (all-or-nothing). Error codes: `ingestion_disabled`, `source_not_enabled`, `connector_missing`, `connector_failed`, `invalid_input`.
- `apps/api/app/cli.py`: new `ingest --source <key>` command. It never asks for a password (`needs_password=False`) and commits only after a successful run. `create-agency` and `set-password` are unchanged and still prompt.
- `apps/api/tests/test_ingest_cli.py`: kill switch off, unknown source, PLANNED source refused, missing connector, success (committed, no password prompt), repeat run updates, bad record rolls back the whole run, connector error, wrong connector source key.

**Verification — passed:** focused CLI tests and the full Backend suite: 364 passed, 1 xfailed, 1 warning in 48.47s on a disposable PostgreSQL 16 (Docker, 127.0.0.1:55432; not a development database).

**Not in S2.4:** run records and counters, 90-day cleanup (S2.5), last-run status in the Frontend (S2.6). With every source still `planned`, the real `ingest` command refuses all sources by design.

**S2.4 status: COMPLETE.** The F7 status matrix row for S2 stays open until S2.5–S2.6 are done.
**Next:** S2.5 — run status records and 90-day Gone cleanup.


## F7 / S2.5 progress — ingestion run history — 2026-11-25

**Scope:** persist an independent execution history for each actual ingestion run.

**Implementation:**
- `cmd_ingest` validates the kill switch, source status and connector registration before creating a run.
- A `running` record is committed in its own transaction before ingestion starts.
- Listing ingestion runs in a separate transaction.
- Successful runs are finalized as `succeeded`, with records seen, created and updated counters.
- Failed runs are finalized as `failed`, with a bounded error message. Listing changes are rolled back independently, preserving the run record.
- Gate rejections do not create run records because no ingestion execution has started.
- `listings_marked_gone` was initially zero because absence from a partial category page is not sufficient evidence of Gone. S2.5 now marks only positively identified out-of-scope transitions; the Sheypoor short-term category parser emits an explicit observation.

**Verification:** pending.

**Not included at that point:** 90-day Gone cleanup and Frontend last-run status. The S2.5 follow-up implementation is recorded below; S2.6 remains open until Frontend status is implemented and verified.

## F7 / S3.sheypoor — preparation log — 2026-11-26

**Status: first connector by owner priority. Commercial crawling of public ad pages is owner-approved; implementation and operational validation remain pending.**

- Official API or partner access: none found by search (2026-11-25). Two unofficial MIT-licensed projects use the site's own JSON API (`www.sheypoor.com/api/v10.0.0`); one of them uses a Chrome-impersonating client, which our rules forbid.
- Owner reports reviewing the site's terms and finding no restriction preventing the intended commercial use of public listing pages. This is recorded as owner confirmation, not an independent legal opinion.
- robots.txt was read via `curl` from WSL on 2026-11-25 (HTTP 200; see `docs/listing-sources.md`). Disallowed paths and query patterns must be respected. No evasion, proxy rotation, fingerprint spoofing or CAPTCHA bypass.
- `/faq` was seen only as a search snippet (ad posting, editing, payments, shops, secure purchase). It showed no statement about automated access. `/create-shop-landing` could not be retrieved.
- Owner-only detection is unverified. Hypothesis to test on real samples: ads from a Sheypoor shop are business sellers. Seller phone is reportedly hidden behind a tap in the app (third-party source), so do not rely on `owner_phone`.
- Design notes from the S2 contract: a connector yields raw mappings with the keys of `NormalizedListing`; it has no database access, so `city_id` stays `None` unless resolved elsewhere. `run_source` fetches everything before writing, so rate limiting and the stop on `403`/`429` must live inside the connector.
- Remaining work: add captured public-page fixtures, implement the Sheypoor page-discovery and detail parser, add offline and live integration tests, then verify the connector operationally. Sheypoor remains `planned` in the source registry until its connector passes acceptance tests.


## F7 / shared extraction contract — implementation progress — 2026-11-26

**Implemented in the review workspace; not yet applied to the owner's WSL checkout.**

- Expanded `NormalizedListing` to 46 persisted source-derived fields aligned with `Property`, including raw/normalized location, physical attributes, legal and occupancy fields, prices, and deal-specific terms. Added `seller_type` (`private_person`, `agency`, `unknown`) for evidence-based owner-only filtering.
- Added migration `0007` for the expanded `source_listings` columns and append-only `source_listing_field_evidence`; evidence stores only field values, source section, extraction method, confidence and conflict marker. No HTML, full description or images are stored.
- Added migration `0008` to make `Property.is_corner` and `Property.ownership_dang` nullable, so an unknown value is not silently represented as `false` or `6`. Existing rows are preserved during upgrade; downgrade maps NULL to legacy defaults.
- Mapper now validates existing controlled vocabularies, rejects unsupported values such as `residential`, handles Persian/Arabic numbers, and does not treat zero as a real price. `observed_fields` preserves previous values when a field is absent from a later fetch and clears values only when the field is explicitly observed empty.
- Listing conversion now pre-fills all source-derived Property fields and uses `exclude_unset=True` so Pydantic defaults do not overwrite extracted values. Listing API schema exposes the expanded extraction fields.
- Sheypoor is first in the source registry; Divar is second. Both remain `planned` until their connectors pass tests and operational acceptance.

**Verification performed in the review workspace:** `tests/test_ingestion_mapper.py`, `tests/test_property_schema.py` and `tests/test_listings_service.py`: 61 passed; Python `compileall` passed; Alembic revision graph has one head (`0008`); all persisted `NormalizedListing` fields have matching `source_listings` columns. PostgreSQL-backed service/migration tests and Frontend typecheck were not run in this workspace because the uploaded archive environment does not include `psycopg` or `node_modules`.


## F7 / S3.sheypoor — offline parser first slice — 2026-11-26

**Status: parser implemented in the review workspace; discovery/fetch runner and live connector are not implemented. Source remains `planned`.**

- Added `apps/api/app/ingest/sheypoor.py`, a network- and database-free parser using Python's standard library. It parses JSON-LD, breadcrumbs, public seller-card labels and `/v/<slug>-<id>.html` links.
- Category parser deduplicates public listing links and validates Sheypoor host/path before returning IDs and URLs. The submitted category HTML produced 27 unique listing links.
- Detail parser maps only fields supported by the current normalized ingestion contract. It ignores image URLs and does not return full descriptions or masked phone numbers.
- Short-term category evidence (`اجاره کوتاه مدت ویلا، سوئیت`) causes the parser to reject the record (`None`). Unknown/unsupported deal categories are also rejected rather than guessed.
- Seller classification is conservative: a generic account label such as `کاربر شیپور` remains `unknown`; explicit business identity in the ad description can produce `agency`. No sample currently provides sufficient evidence for `private_person`.
- Area semantics are conservative: apartment `floorSize` maps to built area; garden/land context maps to land area; an ambiguous villa area is not guessed as built area. The garden sample's 1,000 m² area is retained as land area, while its 80 m² prose claim is not promoted to a structured built-area field. Building age is not converted into a guessed construction year.
- Added `tests/test_sheypoor_parser.py` with small synthetic HTML fixtures for category link extraction, structured field mapping, ambiguous land/building area, short-term rejection and agency evidence. The raw submitted pages are not stored as project fixtures.

**Verification in this review workspace:** `py_compile` passed. Focused parser + mapper tests: 38 passed using a temporary `phonenumbers` import stub because this isolated archive environment lacks that declared dependency and cannot reach PyPI. The stub was outside the project and does not modify project code. The parser was also run directly against the four supplied HTML pages: 27 category links found; personal listing parsed as `sale` / `apartment` / seller `unknown`; agency-indicator sample parsed as `sale` / `villa` / seller `agency`; short-term sample rejected. This is fixture validation only, not a live connector or full API test.

**Next:** refine field extraction against more sanitized cases, add connector fetch/discovery with explicit robots allowlist and conservative request pacing, stop immediately on `403`/`429`, add connector lifecycle tests, then run a tightly limited live validation. Do not enable Sheypoor yet.


### Sheypoor S3 progress (2026-11-26)

- [x] Offline parser from owner-supplied HTML samples.
- [x] Public category/detail transport with robots.txt gate, strict host/path checks, bounded page count, conservative delay, and stop-on-403/429 behavior.
- [x] Connector registered while source remains `planned` and therefore not executable.
- [x] Explicit `observed_fields` propagation to preserve absent fields during refresh.
- [x] Fake-transport tests; no live connector run performed.
- [ ] Run focused API tests in the user's environment.
- [ ] Review live request policy and run a separately approved, limited live validation.
- [ ] Complete operational acceptance before changing source status to `enabled`.

### Sheypoor offline ingestion integration (2026-11-26)

- Added an end-to-end offline test for `SheypoorConnector -> run_source -> mapper -> ingest_listings -> SourceListing`.
- The test uses fake HTTP responses and a minimal synthetic page; it performs no live network access.
- Assertions cover source identity, sale classification, apartment type, built area, numeric price, conservative `seller_type=unknown`, field evidence persistence, and the invariant that ingestion does not create `listing_inbox` rows.
- Sheypoor remains `planned`; the test factory injection is only a test seam and does not bypass production CLI source-status or global kill-switch checks.

## F7 / S2.5 follow-up — Gone lifecycle and retention — 2026-11-26

**Implemented in the review workspace; WSL verification pending.**

- Added the source-independent `OutOfScopeListing` observation to the connector contract. A connector can emit this only when a detail page positively identifies a known out-of-scope state; unknown/unparseable pages remain non-events.
- Sheypoor now emits an explicit out-of-scope observation for short-term rental/accommodation categories rather than dropping the listing identity. Existing `source_listings` rows matching `source + external_id` are marked Gone with `gone_at`; new unknown out-of-scope identities do not create rows.
- A valid in-scope observation in the same run takes precedence over a duplicate out-of-scope signal. Repeated out-of-scope observations do not reset `gone_at`. A later valid upsert restores the listing.
- `SourceIngestionRun.listings_marked_gone` now records the actual count.
- Added `count_expired_gone_listings()`, `purge_expired_gone_listings()` and `python -m app.cli purge-gone [--retention-days 90]`. The CLI defaults to a dry run; actual deletion requires `--execute`. The default retention is 90 days; only rows with `is_gone=true` and a non-NULL `gone_at` at/before the cutoff are deleted. Existing FK cascades remove `ListingInbox` and `SourceListingFieldEvidence`; converted `Property` records remain.
- No migration was required. No scheduler was activated; the CLI is ready for a separately configured daily scheduler.
- Crucial limitation: absence from the current partial/capped category page does not mark a listing Gone. Only explicit out-of-scope detail-page evidence does so.
- Added parser, connector, runner-cycle, lifecycle and CLI tests. PostgreSQL test execution and exact counts are pending in the owner's WSL environment.

**Next:** run the focused PostgreSQL test command in `docs/testing.md`; then address S2.6 (Frontend last-run status) and continue Sheypoor operational acceptance separately. Sheypoor remains `planned`.

## F7 / S2.5–S2.6 verification — 2026-11-26

**Environment.** Independent re-run in a Linux review sandbox (Python 3.12, PostgreSQL 16, Node 22, isolated database `eskanban_test_run_20261119`). This is not the owner's WSL environment (Python 3.14, PostgreSQL 18); the WSL re-run is still recommended for version parity.

**S2.6 — Frontend last-run status (implemented earlier in the working tree; verified here).**
- `GET /api/v1/ingestion/status` (Manager only, `require_manager`) returns every registered source with its latest `SourceIngestionRun`: status, start/finish time and the counters `records_seen`, `listings_created`, `listings_updated`, `listings_marked_gone`.
- `apps/web/src/app/[locale]/listings/page.tsx` requests it only for a Manager and renders `IngestionStatusPanel`; an Advisor never triggers the request. A 401 redirects to login; any other failure shows a translated "unavailable" message and the rest of the Listings page keeps working. The Backend remains the authorization boundary.
- Tests: `IngestionStatusPanel.test.tsx` (3), `listings/page.test.tsx` (7), `test_ingestion_status_api.py` (4).

**Defects found and fixed during this verification.**
1. Two tests still assumed that a file without an explicit dang counts as six-dang. Migration 0008 and `PropertyCreate.ownership_dang = None` made unknown dang `NULL`, and `NULL` correctly never matches `min_dang` / `max_dang`. The product code was right; the tests were stale. `tests/test_property_service.py::test_filters` now expects `{"min_dang": 6}` to match nothing unless a file has an explicit 6, and `tests/test_properties_api.py::test_document_dimensions_round_trip_and_filter_over_http` creates an explicit six-dang file and asserts that the unknown file is not returned.
2. `ruff check .` (the CI command) reported 34 errors in uncommitted files (E501 line length, I001 import order, F401 unused import). Fixed; those 10 files were also formatted with `ruff format`.

**Results (2026-11-26, sandbox).**
- Backend `pytest -q`: before the test fix 403 passed, 2 failed, 1 xfailed; after it **406 passed, 1 xfailed, 0 failed** (the xfail is the intentional strict one in `test_tenancy_statement_shapes.py`). This includes the full migration chain up to 0008 and the downgrade to base at fixture teardown.
- Backend `ruff check .`: all checks passed.
- Frontend `vitest run`: **34 files, 340 tests passed**, no errors. `tsc --noEmit` passed. `next build` passed; `/[locale]/listings` is a dynamic route.
- In the owner's WSL run of the same day, 32 files / 320 tests passed, and two files (`dashboard/page.test.tsx`, `files/new/page.test.tsx`, 20 tests together) did not run because Vitest reported `Timeout waiting for worker to respond` while spawning 32 workers on `/mnt/c` (about 20 s of startup each). 320 + 20 = 340 matches the sandbox total. It is an environment startup timeout, not a test failure, but those two files must be run on their own in WSL to count (see `docs/testing.md`).

**Still open (not verified, do not mark done).**
- Manual browser check of the ingestion panel (fa and en, Manager vs Advisor, 503 from the API, never-run source). Until recorded, the S2 Frontend box stays open.
- Re-run of the backend suite on the owner's PostgreSQL 18; the CI PostgreSQL 16 parity item is unchanged.
- Sheypoor live acceptance (S3.sheypoor): update (2026-12-05) — `sheypoor` status was flipped to `ENABLED`; a live `ingest --source sheypoor` run succeeded (seen=10, created=8, updated=0, restored=0, marked_gone=0), with no errors. No scheduler is enabled for `purge-gone`.
- S3.divar: connector/parser/offline tests existed since commit ece3f78 but were unregistered and `PLANNED`; as of 2026-12-05 `divar` is registered in the connector registry and its source status is `ENABLED` (owner decision, Divar now first in priority). The global kill switch (`ESKANBAN_INGESTION_ENABLED`) stays `false` by default, so no live run starts automatically. Live/operational acceptance (first real `ingest --source divar` run, rate-limit/robots behavior in production) is still pending. S3.ihome and S4 are not started (no connector code exists for iHome yet). S3.sheypoor: live validation completed 2026-12-05 (see note above); status is now `ENABLED`.
- S3.kilid: connector, parser, offline tests and fixtures already existed (`test_kilid_connector.py`, `test_kilid_parser.py`, `tests/fixtures/ingestion/kilid/`) and `kilid` was already registered in `app/ingest/registry.py`; as of 2026-12-05 its source status was flipped to `ENABLED` per owner decision. The access gate in `docs/listing-sources.md` for Kilid still reads "To be checked (many ads may be from agencies)" — not confirmed the way Sheypoor's ToS/robots review was. The global kill switch stays `false` by default, so no live run starts automatically; live/operational acceptance and the agency-ad scope question are still pending.

## F8 — Listing assignment and rejection history — implementation in review workspace

**Scope:** move the agency listing inbox from a shared advisor queue to a single-responsible-user workflow while retaining one `ListingInbox` row per `(agency_id, source_listing_id)`.

### Approved design decisions

- `SourceListing` remains global. `ListingInbox` remains tenant-owned and unique per agency/source listing; do not create one inbox row per advisor.
- Every inbox row has exactly one `assigned_user_id`. A new row created by **Add from link** or **Adopt collected listing** is assigned to the authenticated creator/adopter. Re-adding an existing inbox item must not silently steal its assignment. Existing rows are backfilled to an active agency Manager where possible (otherwise the earliest active agency user), so the Manager can redistribute the legacy queue.
- Managers can see all inbox rows in their agency and reassign an unconverted listing to an active user in the same agency. Advisors can see and act only on rows currently assigned to themselves.
- A rejection requires a non-empty reason and creates an append-only `listing_inbox_events` record with event type, reason, actor, the responsible user at rejection time and timestamp. Legacy `dismissed` rows keep their status, but their historical reason/actor/time cannot be reconstructed and are not fabricated.
- Reassignment creates a separate append-only assignment event containing previous and new responsible users. Reassigning a dismissed listing reopens its inbox status to `new` for the new assignee; it does **not** delete or rewrite the prior rejection event.
- Managers can view the complete event history after any reassignment. The current assignee can view that listing's history; a former assignee loses access after reassignment.
- Converting a listing creates the Property file for the current responsible user, including when a Manager performs the conversion. A converted listing cannot be reassigned.
- Backend authorization is authoritative. Hiding controls in the Frontend is not a security boundary.

### Implementation checklist

- [x] Add `listing_inbox.assigned_user_id` with a migration backfill to an active agency user.
- [x] Add append-only `listing_inbox_events` for rejection and assignment history.
- [x] Assign new Add-from-link and Adopt rows to the authenticated user; preserve existing assignment on duplicate add/adopt.
- [x] Restrict Advisor list queries and item actions to the current assignee; retain Manager agency-wide visibility.
- [x] Require a rejection reason and persist actor, reason and timestamp.
- [x] Add Manager-only reassignment with same-agency active-user validation and status reopen while preserving history.
- [x] Preserve the assigned advisor as Property owner when converting, including Manager-triggered conversion.
- [x] Add history and assignment APIs plus the Frontend BFF route.
- [x] Add Frontend responsible-user display, Manager reassignment, rejection-reason form, history view and Manager filters.
- [x] Add Persian and English messages and assignment/rejection tests.
- [ ] Run PostgreSQL migration and focused Backend tests in a complete Python environment.
- [ ] Run Frontend Vitest, TypeScript typecheck and production build in an environment with `node_modules`.
- [ ] Perform browser verification for Manager, assigned Advisor and former Advisor after reassignment.
- [ ] Record exact test counts and deployment acceptance before closing F8.

**Current verification limitation:** the uploaded review workspace does not contain `phonenumbers`, `psycopg`, or a complete Frontend `node_modules`. The focused non-database Backend tests passed (42) using a temporary `phonenumbers` import stub outside the project. PostgreSQL-backed API/migration tests could not start because `psycopg` is missing. Python `compileall`, application import and Alembic single-head graph checks pass. Changed TS/TSX files have zero TypeScript syntax diagnostics via `transpileModule`, but full `tsc --noEmit`, Vitest and Next build remain unverified because `npm ci` timed out and dependencies could not be downloaded. Do not mark F8 complete until the unchecked environment-dependent items pass.

## P0 — Agency neighborhood exclusions

**Scope:** a Manager can ban a neighborhood for the whole agency. Builds on the per-user neighborhood preferences (migration 0010).

### Approved design decisions

- The ban is stored per agency in `agency_neighborhood_exclusions`; it never changes `SourceListing.is_gone` or `gone_at`, and other agencies are unaffected.
- It applies to every user of the agency, including the Manager, and wins over a user's own include preference.
- Only a Manager can change it (`PUT /api/v1/listings/agency-neighborhood-exclusions`); every role can read it.
- A listing without a district is never matched by a ban and stays visible (current behavior, to be confirmed as a product decision).
- Pending Inbox rows (`new`, `dismissed`) in a banned neighborhood are hidden; rows already `converted` stay visible. Adopting a banned listing by id is refused with 404.

### Implementation checklist

- [x] Migration 0011 and model `AgencyNeighborhoodExclusion`.
- [x] Manager-only replace endpoint and readable list endpoint.
- [x] Filter on the collected listings list for all roles; agency ban wins over a user include.
- [x] Filter on the agency Inbox list and refusal of adopt-by-id for banned listings.
- [x] Focused tests (`eskanban_test`): 13 passed (exclusions + neighborhood preferences).
- [x] Add from link refuses a new Inbox row for a banned neighborhood with 422 (default chosen; still to be confirmed as a product decision). Existing Inbox rows follow the list rules.
- [ ] Confirm how tenant scoping is enforced for the new table: no database-level row-level security exists in the migrations (checked 2026-12-04); isolation is application-level.
- [ ] BFF route and Manager UI; read-only display for Advisors.
- [ ] Verify `alembic downgrade 0010` on a disposable database.
- [x] Full Backend suite on `eskanban_test` (2026-12-04, reported by the owner): 580 passed, 1 xfailed, 1 warning.
