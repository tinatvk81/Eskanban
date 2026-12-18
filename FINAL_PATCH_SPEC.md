# Eskanban --- FINAL PATCH SPECIFICATION

**Baseline:** `master` at commit `7baa886`\
**Purpose:** Implement the collected-listings repository as a shared
source catalogue with strictly personal user actions, without changing
the existing agency inbox workflow.

> This document is the authoritative implementation specification. It is
> **not** a `git apply`-ready unified diff. The repository source must
> be inspected at the target commit before translating these
> requirements into code. Do not apply it as a Git patch.

## 1. Product decisions --- fixed scope

1.  `SourceListing` is the shared catalogue of all successfully
    collected listings.
2.  Every authorized member of an agency (manager or advisor) can browse
    the same collected catalogue.
3.  No listing assignment-to-advisor feature is included in this work.
4.  Every user's actions on a collected listing are personal:
    -   hide/reject affects only that user;
    -   pin/unpin affects only that user;
    -   adding to a property file creates a file owned by that user;
    -   a user's actions must not change another user's view or state.
5.  The manager is an ordinary independent user for personal listing
    actions. A manager's personal hide/pin must not affect advisors, and
    vice versa.
6.  Existing `ListingInbox` and `ListingInboxEvent` agency workflow
    remains separate and retains its current semantics. Do not repurpose
    its dismiss, pin, assignment, or event behavior for the collected
    catalogue.
7.  A given user may add a given source listing to their own property
    files at most once. Enforce this in the database, not only in the
    UI. Different users may each add the same source listing once.
8.  Do not fabricate missing listing data. `Property.city_id` and
    `Property.deal_type` are required; if a collected listing lacks
    required values, the add-to-property flow must ask for the missing
    values or return a clear validation response.

## 2. Current baseline facts to preserve / verify

The baseline inspection reported:

-   Alembic head: `0013`.
-   Existing migrations include
    `0012_neighborhood_catalog_and_listing_pins.py` and
    `0013_source_listing_hides.py`.
-   Existing models include `SourceListing`, `ListingInbox`,
    `ListingInboxEvent`, `ListingInboxPin`, and `SourceListingHide`.
-   `Property` has `owner_user_id`.
-   `create_property(...)` already supports creating a property for the
    current actor and records the create event.
-   Collected API schema is `CollectedListingOut` and page schema is
    `CollectedListingPage`.
-   Existing collected endpoints include source listing, district
    lookup, collected listing page, adopt, and hide.
-   Existing frontend BFF paths include collected district lookup and
    adopt; the hide route was found under an unexpected nested path:
    `apps/web/src/app/api/listings/collected/[id]/adopt/hide/route.ts`
-   The source cards currently navigate to `/listings?source=...`, which
    is the agency listing page, not a separate collected catalogue page.

Before editing, inspect exact current definitions, foreign keys, tenant
mixins, auth dependencies, migration conventions, API error mapping,
property preparation/validation, and frontend route conventions. Do not
assume the observations above replace source inspection.

## 3. Backend data model

### 3.1 Property provenance and database uniqueness

Add nullable `source_listing_id` to `Property`, referencing
`SourceListing.id`.

-   Existing manually created properties remain valid because the field
    is nullable.
-   A source-derived property stores the originating `SourceListing.id`.
-   Add a database unique constraint/index on
    `(owner_user_id, source_listing_id)`.
-   Ensure the database's NULL semantics allow multiple ordinary
    properties with `source_listing_id IS NULL`.
-   Preserve existing agency/tenant ownership and property visibility
    rules.
-   Do not use a global unique constraint on `source_listing_id`: two
    different users must be able to create their own property from the
    same collected listing.
-   Before creating a property, check for an existing property for
    `(actor.user_id, source_listing_id)` and return a stable conflict
    response if found. The DB constraint remains the final concurrency
    guard.
-   Catch the unique-constraint race and translate it into the same
    conflict response; do not leak raw SQL errors.

### 3.2 Personal pin model

Do not use `ListingInboxPin` for collected-catalogue personal pins.

Create a separate personal pin model/table referencing `SourceListing`
and the authenticated user. Choose the exact tenant columns and FK
pattern to match the project's established authorization model.

-   Enforce one pin row per personal scope and source listing with a
    unique constraint.
-   Pin and unpin are idempotent.
-   Only the current actor's pin is read or changed.
-   A user's pin state must not be inferred from `ListingInboxPin`.

### 3.3 Personal hide

Reuse `SourceListingHide` if its schema already records the correct
personal identity and has a suitable uniqueness constraint.

-   Verify that hide is scoped to the current authenticated user, not
    merely the agency.
-   If it is only agency-scoped, migrate it to user scope without losing
    existing data; define a safe backfill policy and document it in the
    migration.
-   Hiding a listing excludes it only from that user's collected-list
    response.
-   Unhide behavior may be added if the product UI supports it;
    otherwise do not invent an unrelated workflow.

### 3.4 Migration

Create the next Alembic migration after `0013`.

It must: - add `Property.source_listing_id` and its FK; - add the
`(owner_user_id, source_listing_id)` uniqueness enforcement; - add the
personal pin table and indexes; - alter hide scope only if source
inspection proves the current model is not personal; - include downgrade
operations in reverse dependency order; - avoid modifying historical
migrations; - preserve existing properties, source listings, inbox rows,
pins, and hide records.

## 4. Collected catalogue query and API

### 4.1 Catalogue query

The collected listing query must be based on `SourceListing`, not on an
unscoped join to `ListingInbox`.

-   Return each source listing at most once.
-   Do not let an inbox row belonging to another agency create
    duplicates or leak its status/assignee.
-   If agency-level data is genuinely required, constrain it to the
    authenticated actor's current agency.
-   Personal fields (`is_hidden`, `is_pinned`, `converted_property_id` /
    `already_added`) must be calculated for the current actor only.
-   Do not filter the catalogue based on `ListingInbox.status`,
    `ListingInbox.assigned_user_id`, or another user's hide/pin state.
-   Keep existing source, city, district, search, and pagination filters
    where present.
-   Count query and item query must use equivalent filters so `total`
    and `total_pages` are correct.
-   Preserve stable ordering, preferably newest collected/posted first
    with a deterministic ID tie-breaker.

### 4.2 Collected listing response

Extend `CollectedListingOut` only as needed. It should provide the
frontend with:

-   source listing ID;
-   source and external ID;
-   original source URL;
-   title;
-   price fields already present;
-   city and district fields already present;
-   current actor's `is_pinned`;
-   current actor's `already_added` / existing property ID, if present;
-   all fields needed for in-app detail display.

Never expose another user's personal state or inbox assignment
information.

### 4.3 API endpoints

Keep existing agency inbox endpoints and semantics unchanged.

Provide collected-catalogue endpoints with consistent auth and error
handling:

-   `GET /api/v1/listings/collected` --- list with
    source/filter/pagination.
-   `GET /api/v1/listings/collected/sources` --- source summary for
    catalogue navigation.
-   `POST /api/v1/listings/collected/{listing_id}/hide` --- hide for
    current user only.
-   `POST /api/v1/listings/collected/{listing_id}/pin` --- pin for
    current user only.
-   `POST /api/v1/listings/collected/{listing_id}/unpin` --- unpin for
    current user only.
-   `POST /api/v1/listings/collected/{listing_id}/add-to-property` ---
    create a property owned by current user, once only.

The existing `/adopt` endpoint currently adds to the agency inbox
according to the inspected behavior. Do not silently change its meaning.
Either retain it for backward compatibility or deprecate it explicitly
after checking all callers. Do not have the new personal add action
mutate `ListingInbox`.

The add-to-property request must accept only legitimate missing required
property values (such as city/deal type) and must reuse the existing
property validation and audit/event path. Do not bypass
`create_property`'s established preparation and recording logic. Ensure
the source ID is set on the created Property within the same
transaction.

Return: - success with the created property ID and appropriate property
response; or - conflict if the current user already added this source
listing; or - validation error listing missing required fields.

## 5. Frontend and BFF

### 5.1 Separate catalogue page

Create or adapt a dedicated collected-catalogue page. It must not be the
agency inbox page.

-   Source cards navigate to the catalogue with the selected source
    filter, e.g. `/listings/collected?source=divar` (use the app's
    actual locale/routing convention).
-   The page loads actual API records; no fixtures, sample cards, or
    fabricated listing data.
-   Support source selection, text search and existing geographic
    filters where available.
-   Pagination must allow page sizes such as 8, 10, and 20.
-   Show a real empty state when the source has no collected records.
-   Display title, price, city, district, source, and original listing
    link.
-   Open a detail view inside Eskanban and retain a separate link to the
    original source listing.
-   Use current API response fields; do not derive missing prices or
    locations.

### 5.2 Personal actions

Each card/detail view must: - show pin state for the current user and
allow pin/unpin; - allow hide/reject for the current user; - show an
explicit "already added" state and disable repeat add-to-property when
the API says it is already added; - after successful add, update the
local item state without requiring a full page reload; - handle conflict
responses gracefully (including a second browser tab / concurrent
request); - never call agency inbox dismiss or inbox pin endpoints for
collected-catalogue actions.

### 5.3 BFF routes

Create correctly located BFF routes for each new endpoint, following
existing token/session forwarding patterns.

Fix the anomalous hide route path: the current discovered file is nested
under `[id]/adopt/hide/route.ts`, while the intended URL is
`/api/listings/collected/[id]/hide`. Ensure the filesystem route matches
the URL and remove the erroneous route only after checking
imports/callers.

Keep BFF request/response types aligned with backend schemas. Do not
hardcode auth tokens or expose them to client code.

### 5.4 Agency inbox isolation

The existing `/listings` agency inbox must continue to work as before: -
its dismiss remains agency-workflow dismiss; - its pin remains the
existing inbox pin; - its assignment and event history remain intact; -
source catalogue operations do not mutate these records.

## 6. Tests required before merge

### Backend tests

Add/update tests covering:

1.  Two users in one agency see the same collected source listing.
2.  User A hides a listing; user B and the manager still see it.
3.  User A pins a listing; user B and the manager do not see it as
    pinned.
4.  Unpin by one user does not affect another user's pin.
5.  The collected query returns one row per `SourceListing`, even if
    multiple inbox rows exist across agencies.
6.  A listing is not excluded or modified because of another agency's
    inbox status or assignee.
7.  User A can add a source listing once.
8.  A second add by user A returns conflict and creates no second
    property.
9.  User B can add the same source listing once to their own property
    files.
10. Concurrent duplicate requests are stopped by the DB unique
    constraint and mapped to conflict.
11. Missing required city/deal type returns a validation error and
    creates no partial property.
12. The add operation does not create, dismiss, pin, or assign a
    `ListingInbox` row.
13. Existing agency inbox tests continue to pass.
14. Migration upgrade and downgrade work against the project's supported
    database.

### Frontend tests

Add/update tests covering:

1.  Source cards navigate to the dedicated collected catalogue route
    with the selected source.
2.  Catalogue renders actual API items and source/original URL.
3.  Pagination and page-size changes call the correct API query.
4.  Detail view opens in-app and original URL remains accessible.
5.  Personal pin/hide update only the current UI state.
6.  Already-added item is disabled and visibly identified.
7.  Conflict response is rendered as already added.
8.  Empty source catalogue renders a real empty state.
9.  Agency inbox behavior and tests remain unchanged.

### Quality gates

Do not commit or push until all are clean:

-   backend test suite;
-   frontend typecheck;
-   frontend tests (use a stable worker configuration if the environment
    has worker-startup limits; do not treat worker startup errors as
    passing tests);
-   frontend production build;
-   Alembic migration upgrade/downgrade verification;
-   Docker/container build and health verification;
-   review `git diff` and ensure only approved task files are staged.

Stage only files belonging to this feature. Preserve unrelated dirty
files.

## 7. Explicit non-goals

Do not implement: - assignment of collected listings to advisors; -
changes to the agency inbox's established dismiss/pin/assignment
semantics; - cross-user sharing of personal hide/pin state; - automatic
creation of property files with fabricated required values; -
sample/demo listings to make an empty source look populated; - changes
to ingestion enablement or source crawling configuration unless
separately requested.

## 8. Acceptance criteria

The patch is accepted only when all are true:

-   Every authorized agency member sees the same shared collected
    catalogue.
-   Each user sees only their own hide/pin/already-added state.
-   A personal action never changes another user's catalogue state.
-   One user cannot create more than one property from the same source
    listing.
-   Different users can each create their own property from that source
    listing once.
-   The collected catalogue is separate from the agency inbox.
-   Source cards open the actual filtered catalogue.
-   Every displayed record comes from the real collected database.
-   The in-app detail and original source link both work.
-   Existing agency inbox behavior and data remain unchanged.
-   All required quality gates pass.

## 9. Implementation report required

When delivering the actual code patch, include:

-   exact files changed;
-   migration revision and constraints added;
-   API request/response contracts;
-   frontend routes and user flows;
-   test commands and actual results;
-   deployment/container verification results;
-   any remaining limitations.

Do not label the work "complete", "tested", or "deployed" unless the
corresponding checks were actually run and passed.
