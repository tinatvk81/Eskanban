"""Same as debug_divar_fetch.py but with a longer delay between detail
requests, to test whether slowing down avoids the anti-bot shell page.
Diagnostic only."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.ingest import divar as d
from app.ingest.divar_connector import DivarConnector

connector = DivarConnector(delay_seconds=6.0, max_listings=5)
robots = connector._robots()
category = d.BASE_URL + "/s/mashhad/real-estate"
category_html = connector._get(category)
links = d.parse_category_html(category_html)[: connector._max_listings]

for i, link in enumerate(links):
    url = link["url"]
    try:
        connector._assert_detail_url(url)
        if not robots.can_fetch(connector._user_agent, d.quoted_divar_url(url)):
            print(f"[{i}] SKIP robots"); continue
        html = connector._get(url)
    except Exception as e:
        print(f"[{i}] FETCH_ERROR {e}"); continue
    parser = d._load_page(html)
    state = d._preloaded_state(parser)
    post = (state.get("currentPost") or {}).get("post") or {} if state else {}
    token = post.get("token")
    print(f"[{i}] len={len(html)} token={token!r} title={(post.get('seo') or {}).get('webInfo', {}).get('title')!r}")
