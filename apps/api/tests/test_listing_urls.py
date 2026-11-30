from urllib.parse import quote

from app.domain.listing_urls import MAX_EXTERNAL_ID_LENGTH, external_id_from_url
from app.ingest import sheypoor

SLUG = "آپارتمان-۱۲۰-متری-در-وکیل-آباد-مشهد-" * 3


def test_sheypoor_id_matches_the_crawler_pattern():
    # A manually added ad and the crawled ad must end up as one source_listings row.
    assert sheypoor._LISTING_ID_RE.pattern == __import__(
        "app.domain.listing_urls", fromlist=["x"]
    )._SHEYPOOR_ID_RE.pattern


def test_sheypoor_long_percent_encoded_link_uses_the_numeric_id():
    url = f"https://www.sheypoor.com/v/{quote(SLUG)}123456789.html"
    assert len(url) > MAX_EXTERNAL_ID_LENGTH
    assert external_id_from_url("sheypoor", url) == "123456789"


def test_sheypoor_raw_persian_link_and_query_string_give_the_same_id():
    base = f"https://www.sheypoor.com/v/{SLUG}123456789.html"
    assert external_id_from_url("sheypoor", base) == "123456789"
    assert external_id_from_url("sheypoor", base + "?utm_source=x#top") == "123456789"


def test_sheypoor_id_agrees_with_parse_category_html():
    url = f"https://www.sheypoor.com/v/{quote(SLUG)}987654321.html"
    html = f'<html><body><a href="{url}">ad</a></body></html>'
    found = sheypoor.parse_category_html(html)
    assert [item["external_id"] for item in found] == [external_id_from_url("sheypoor", url)]


def test_divar_token_is_used():
    url = f"https://divar.ir/v/{quote(SLUG)}/AaBbCc1d"
    assert external_id_from_url("divar", url) == "AaBbCc1d"


def test_unknown_shape_falls_back_to_a_short_stable_hash():
    url = "https://divar.ir/s/mashhad/" + "x" * 400
    first = external_id_from_url("divar", url)
    assert first.startswith("url-")
    assert len(first) <= MAX_EXTERNAL_ID_LENGTH
    assert first == external_id_from_url("divar", url + "?a=1#b")
    assert first != external_id_from_url("divar", url + "y")


def test_result_is_always_short():
    for source in ("sheypoor", "divar", "kilid", "anything"):
        for url in (
            "https://example.com/" + "a" * 480,
            f"https://example.com/{quote(SLUG * 5)}",
            "https://example.com",
        ):
            assert 0 < len(external_id_from_url(source, url)) <= MAX_EXTERNAL_ID_LENGTH
