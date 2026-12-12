"""Diagnostic-only script: reproduces parse_detail_observation's checks
step by step against REAL fetched HTML, to find exactly where each of the
8 'None' listings fails. Does not modify any production code or data."""

import json
import sys
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # apps/api on sys.path

from app.ingest import divar as d
from app.ingest.divar_connector import DivarConnector

OUT_DIR = Path("/tmp/divar_debug")
OUT_DIR.mkdir(exist_ok=True)

connector = DivarConnector()
robots = connector._robots()
category = d.BASE_URL + "/s/mashhad/real-estate"
category_html = connector._get(category)
links = d.parse_category_html(category_html)[: connector._max_listings]

print(f"=== category links found: {len(links)} ===\n")

for i, link in enumerate(links):
    url = link["url"]
    print(f"--- [{i}] {url} ---")
    try:
        connector._assert_detail_url(url)
        if not robots.can_fetch(connector._user_agent, d.quoted_divar_url(url)):
            print("  SKIP: robots disallows")
            continue
        html = connector._get(url)
    except Exception as e:
        print(f"  FETCH_ERROR: {type(e).__name__}: {e}")
        continue

    fname = OUT_DIR / f"sample_{i}.html"
    fname.write_text(html, encoding="utf-8")
    print(f"  saved: {fname}  len={len(html)}")

    parser = d._load_page(html)
    state = d._preloaded_state(parser)
    if not state:
        print("  RESULT: None  <- _preloaded_state returned None/empty")
        print(f"  scripts_found={len(parser.scripts)}  "
              f"marker_present={d._STATE_MARKER in html}")
        continue

    post = (state.get("currentPost") or {}).get("post") or {}
    token = post.get("token")
    if not isinstance(token, str) or not d._DIVAR_TOKEN_RE.fullmatch(token):
        token = d.external_id_from_path(urlparse(url).path)
    if not token:
        print("  RESULT: None  <- no usable token")
        continue

    city = post.get("city") or {}
    city_slug = city.get("slug")
    print(f"  city_slug={city_slug!r}")
    if isinstance(city_slug, str) and city_slug != "mashhad":
        print("  RESULT: OutOfScopeListing (city)")
        continue

    web_info = (post.get("seo") or {}).get("webInfo") or {}
    category_persian = str(web_info.get("category_slug_persian") or "")
    slugs = d._collect_category_slugs(post)
    slug = d._pick_category_slug(slugs)
    title_value = web_info.get("title")
    listing_title = title_value.strip() if isinstance(title_value, str) else ""

    print(f"  collected_slugs={slugs}")
    print(f"  picked_slug={slug!r}")
    print(f"  listing_title={listing_title!r}")

    all_widget_text = " ".join(d._walk_all_strings(post.get("sections", {})))
    haystack = " ".join((category_persian, slug or "", listing_title, all_widget_text))
    if d._is_short_term_listing(slug, haystack):
        print("  RESULT: OutOfScopeListing (short_term)")
        continue

    if not listing_title:
        print("  RESULT: None  <- empty listing_title")
        continue

    if slug and (slug.endswith("-sell") or slug.endswith("-rent")):
        print(f"  RESULT: would PARSE OK  (slug={slug})")
    else:
        print(f"  RESULT: None  <- slug does not end with -sell/-rent: {slug!r}")
