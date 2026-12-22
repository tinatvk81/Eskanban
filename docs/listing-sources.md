# Listing sources registry

Last updated: 2026-11-26. Owner: Tina. This file is the human-readable list of every site we ingest listings from, or may ingest from later. The code registry lives in `apps/api/app/domain/sources.py` (created in F7 slice S1) and must match this file.

Scope (owner decision 2026-11-22): Mashhad, all real-estate categories, owner-posted (personal) ads only. Each discovered listing shows which source it came from. Gone listings are deleted after 90 days.

## How to read this table

- **Status:** `planned` (will be built), `candidate` (found, not decided), `excluded` (decided not to use), `enabled` / `disabled` (once built).
- **Access plan:** `partner-api` (official API or partner access), `add-from-link` (advisor pastes an ad link), `crawl` (automated reading of public pages, only after the access gate below), `none`.
- **Official API:** what was found on 2026-11-22. "Not found" means a search did not find one, not that none exists.

## Sources

| Key | Site | Mashhad entry URL | Type | Official API (found 2026-11-22) | Access plan | Owner-only filter | Status |
|---|---|---|---|---|---|---|---|
| `sheypoor` | Sheypoor (شیپور) | https://www.sheypoor.com/s/mashhad/real-estate | General classifieds | Not found (no official API or partner access found 2026-11-25; an unofficial JSON API exists) | crawl public ad pages (first connector; owner-approved 2026-11-26) | Classify as `private_person`, `agency` or `unknown` using page evidence; account display name alone is insufficient | planned |
| `divar` | Divar (دیوار) | https://divar.ir/s/mashhad/real-estate | General classifieds | Kenar open platform covers managing your own ads and fetching an ad by token. No general search API found. | crawl (second connector; access review before live run) | To be checked | planned |
| `ihome` | iHome (آی‌هوم) | https://ihome.ir | Real-estate portal | Not checked | crawl after the gate | To be checked | planned |
| `kilid` | Kilid (کیلید) | https://kilid.com/buy/mashhad?size=25&skipCount=true&sort=searchDate_desc | Real-estate portal | Not found | crawl after the gate | To be checked (many ads may be from agencies) | planned |
| `donabsh` | 2nabsh (دونبش) | https://www.2nabsh.com/املاک-مشهد/رهن-اجاره-آپارتمان | Real-estate portal | Not checked | crawl after the gate | To be checked | candidate |
| `delta` | Delta (دلتا) | https://delta.ir | Real-estate portal | Not checked | crawl after the gate | To be checked | candidate |
| `maskanyaban` | Maskanyaban (مسکن‌یابان) | https://maskanyaban.ir (example ad: /home/534707/...) | Unknown; could not be identified | Not checked | decide after a manual look | To be checked | candidate |
| `jajiga` | Jajiga (جاجیگا) | https://www.jajiga.com/s/mashhad | Short-term stays | Not checked | none | n/a | excluded (not realtor files; owner may reverse) |
| `jabama` | Jabama (جاباما) | https://www.jabama.com/city-mashhad | Short-term stays | Not checked | none | n/a | excluded (not realtor files; owner may reverse) |

## Candidates found by research (not decided)

| Site | Note |
|---|---|
| Shabesh (شابش, shabesh.com) | Real-estate portal; strong in Tehran. |
| Iranfile (ایران‌فایل, iranfile.net) | Long-running real-estate archive. |
| Hamshahri classifieds (rahnama.com) | General classifieds with a real-estate section. |
| Malkana (ملکانا), Homing (هومینگ), Khane Avval (خانه اول), Melkbank (ملک‌بانک), Aghaye Amlak (آقای املاک) | Mentioned in comparison articles; URLs not verified; some articles are older than one year. |

## Not a source

- pishkhanak.com blog article on real-estate sites: a reference article, not a listing site.

## Access gate (must be recorded before a source is enabled)

For every source, record in the "Gate log" below:

1. Official API or partner access, if one exists: key stored in the environment, never in git.
2. If there is no API and the owner decides to crawl: the owner has read the site's terms and robots rules and recorded the decision.
3. Request rate that is slow and polite; no evasion of blocking (no browser-fingerprint spoofing, no proxy rotation, no captcha bypass). If a source blocks us, it is disabled.
4. Capture whatever the source ad page shows, including (when present): title, price, district, posted time, deal type, property type, owner name, owner phone, address, link to the original ad. A field the page doesn't show is left blank for the advisor to fill in by hand — never invented or looked up elsewhere.
5. Offline fixtures exist for the parser and the connector tests run without network.
6. The way to find owner-posted ads for this source is documented in the table above.

## Gate log

| Date | Source | Gate item | Decision / note |
|---|---|---|---|
| 2026-11-22 | all | Registry created | No source is enabled yet. |
| 2026-11-25 | sheypoor | Official API / partner access | None found by search. The JSON API the site uses is not an official developer API. |
| 2026-11-25 | sheypoor | robots.txt | Read by owner via `curl` from WSL (HTTP 200). For `User-agent: *`, `/trumpet`, `/session`, `/search`, `/pro` and URLs containing `?` are disallowed, with the stated `page_num=` exception. The connector must not request disallowed paths or use evasion. |
| 2026-11-26 | sheypoor | Terms and commercial crawl decision | Owner confirms they reviewed the site's terms and found no restriction preventing the intended commercial use of public listing pages. This is an owner-reported review, not an independent legal opinion. |
| 2026-11-26 |
| sesooot | سه‌سوت   | Sesooot  | planned | sesooot.ir           | sheypoor | Crawl decision | OWNER-APPROVED for the first connector, limited to public listing pages and compliant request paths/rates. Source remains `planned` until connector, fixtures, tests and operational checks pass. |

## Adding or removing a source

1. Add or change the row in the table above and set its status.
2. Add or remove the entry in `apps/api/app/domain/sources.py` (same key).
3. Record the access gate in the Gate log.
4. Add the connector and fixtures (F7 slice for that source), then update `docs/roadmap.md`.
5. Removing a source: set it to `excluded` or `disabled`. This alone does not mark its existing rows Gone; the 90-day purge only deletes rows that have already been explicitly marked Gone.

## Evidence for the API column (2026-11-22)

- Divar Kenar docs: https://divar-ir.github.io/kenar-docs
- Third-party note that Divar has no general public API: https://parse.bot/marketplace/95b1c84a-73c9-4fd2-8312-196f87b9a591/divar-ir-api
- Sheypoor (unofficial tool that uses the site's own JSON API): https://pypi.org/project/sheypoor-mcp/
- Kilid (unofficial tool; states Kilid has no public API): https://pypi.org/project/kilid-mcp/
- Sheypoor FAQ (seen as a search snippet only; no statement on automated access): https://www.sheypoor.com/faq
- Sheypoor shop landing (not retrieved): https://www.sheypoor.com/create-shop-landing
- Comparison articles used for candidates: https://www.irantoprank.com/the-best-real-estate-ad-site/ and https://www.markazeahan.com/top-10-real-estate-software-in-iran/

## Shared ingestion contract (F7 / S2.1)

The shared ingestion contract lives in `apps/api/app/ingest/`:

- `contracts.py` defines `RawListing`, immutable `NormalizedListing`, and the
  network-agnostic `ListingConnector` protocol.
- A connector exposes its stable `source_key` and yields raw records through
  `fetch_listings()`. It does not write to the database. A positively identified
  listing that has moved outside scope is emitted as an `OutOfScopeListing`
  observation, not silently discarded. Unknown/unparseable pages are not treated
  as out of scope.
- `mapper.py` validates source keys, required identity fields, database column
  limits, integer/decimal ranges, Persian/Arabic digits, dates and every controlled
  Property vocabulary. It has no database or network dependency.
- `NormalizedListing` mirrors source-derived Property fields and records seller classification
  (`private_person`, `agency`, `unknown`) separately from the account display name. `observed_fields`
  distinguishes a field absent from a refresh (preserve its previous value) from
  an explicitly observed empty value (clear it).
- Zero is not a valid advertised price. `price_status` distinguishes numeric,
  negotiable, undisclosed and unknown prices.
- `field_evidence` stores compact per-field values, page section, extraction method,
  optional confidence and conflict status; it never stores HTML, images or the full
  ad description.
- The normalized result is intended for global `source_listings` upsert.
  Ingestion must not create tenant-specific `listing_inbox` rows; Lead Routing
  is a separate later operation.
- An explicit out-of-scope transition marks an existing source listing Gone and
  records `gone_at`. Merely not seeing a listing in a partial category page does
  not mark it Gone.
- Offline fixtures and mapper tests must not contact external sites.
- The shared contract does not itself enable a source. Sheypoor is the first
  connector by owner decision (2026-11-26), Divar is second. Sheypoor public-page
  commercial crawling is owner-approved; the connector must still obey its
  `robots.txt` restrictions and must stop rather than evade blocking.

## Ingestion CLI (F7 / S2.4)

`python -m app.cli ingest --source <key>` runs one source and needs no password.

- It does nothing unless `ESKANBAN_INGESTION_ENABLED=true` (default: off), the source is `enabled` in `apps/api/app/domain/sources.py`, and a connector is registered in `apps/api/app/ingest/registry.py`.
- All records are fetched and mapped before anything is written; a bad record or a failing connector stores nothing.
- The registry has one connector registered in code (`sheypoor`, S3.sheypoor transport slice). Registration does not enable a source: every source is still `planned`, so the command refuses all sources until the owner enables one.


## Sheypoor sample-based parser notes (2026-11-26)

Four owner-supplied public HTML samples were inspected. The category page exposed 27 unique `/v/<slug>-<id>.html` links. Detail pages contained JSON-LD `Offer` data and `BreadcrumbList`; one short-term sample used a `WebPage` with a `mainEntity`/`offers` shape instead. Therefore the parser handles both shapes.

Observed sample outcomes:
- Apartment sale: `floorSize=55`, `numberOfRooms=1`, numeric Toman price, account label `کاربر شیپور`; seller remains `unknown`.
- Garden/villa sale: JSON-LD `floorSize=1000`, two rooms, price; the description mentions 80 m² building area but JSON-LD does not provide a distinct built-area field. Parser records the 1,000 m² as land area in the explicit garden context and leaves built area unknown. A business identity phrase in the ad description is treated as an `agency` signal, not as proof of an individual account's identity.
- Short-term accommodation: breadcrumb/category explicitly says `اجاره کوتاه مدت ویلا، سوئیت`; parser rejects it before normalization.

The parser is an offline module only at this stage. It uses Python standard-library HTML parsing, stores no page text/HTML/images, does not expose masked phone values, and does not make HTTP requests. Seller classification is intentionally conservative; no supplied sample is confidently classified as `private_person`.

## Sheypoor connector transport slice (2026-11-26)

- `apps/api/app/ingest/sheypoor_connector.py` implements an injected-transport connector for the public Mashhad category and its public `/v/` detail pages. It fetches and checks `robots.txt` before the category page, checks each detail URL against the parsed rules, uses HTTPS and the Sheypoor host allowlist, rejects query/fragment URLs, caps one run at 10 details, and waits at least 2 seconds after each successful request.
- HTTP 403/429 stops the run; no retries, proxy rotation, browser impersonation, CAPTCHA handling, or private endpoints are used. Unexpected redirects and non-200 responses stop the run.
- The connector is registered in code but `sheypoor` remains `planned`; `validate_source` therefore still blocks execution. No live request is made by tests.
- Parser output now supplies explicit `observed_fields`; the mapper respects that declaration so a field absent from a page does not clear a previously stored value.
- Connector tests use a fake transport and cover robots denial, query URL rejection, 429 stop behavior, and short-term filtering. Live validation remains a separate acceptance step.

### Offline pipeline integration test

A database-backed offline test now exercises the complete Sheypoor path from fake public HTTP responses through the connector, parser, source-independent mapper, and `SourceListing` persistence. It verifies that evidence is persisted, an apartment's `floorSize` maps to built area, seller identity remains `unknown` without sufficient evidence, and no `listing_inbox` record is created. This is not a live-site acceptance test; source status remains `planned`.

## Gone lifecycle and retention (F7 / S2.5)

- A connector may emit `OutOfScopeListing` only when the fetched detail page
  positively identifies an out-of-scope category. The current Sheypoor parser
  does this for short-term rental/accommodation categories. Unknown or
  unparseable pages are ignored and do not change existing listing state.
- An existing matching `source + external_id` row is marked `is_gone=true`
  with `gone_at` set once. A later valid observation restores it through the
  normal upsert path. If an in-scope observation and an out-of-scope signal for
  the same identity occur in one run, the in-scope observation wins.
- A listing is eligible for deletion when `is_gone=true`, `gone_at` is not NULL,
  and `gone_at` is at least 90 days old. Deletion cascades to its `ListingInbox`
  and `SourceListingFieldEvidence` rows. Converted `Property` files are not
  deleted.
- Preview cleanup with `python -m app.cli purge-gone` (default 90 days) or
  `python -m app.cli purge-gone --retention-days 90`. This is a dry run. Actual
  deletion requires the explicit `--execute` flag. A daily scheduler can run
  `python -m app.cli purge-gone --retention-days 90 --execute`, but no server-side
  schedule is enabled yet.
- Do not infer Gone from absence in a category result: current connector fetches
  are capped/partial and are not complete snapshots.

## Add-from-link identity

Added 2026-11-27. An ad added by hand ("Add from link") is stored in `source_listings` under the
same `external_id` the connector would use, so the crawler and a manual add never create two rows
for one ad. The rule lives in `apps/api/app/domain/listing_urls.py`:

- `sheypoor`: the numeric ad id in the `/v/<slug>-<id>.html` path (same regex as the parser;
  a test fails if the two drift apart).
- `divar`: the last path segment of `/v/<slug>/<token>`. Assumption, not verified on a live page;
  re-check it when the Divar connector is built.
- any other source, or a link of unknown shape: `url-` plus a hash of host and path.
- Query strings and fragments are ignored. The id is always at most 120 characters (the column
  size); before this change the whole URL was used, so long links failed with HTTP 500.
- Add-from-link still does NOT open the ad page. It saves the link and whatever the advisor typed.
