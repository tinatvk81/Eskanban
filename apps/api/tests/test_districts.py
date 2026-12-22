from __future__ import annotations

from app.domain.districts import (
    DISTRICTS_BY_CITY,
    curated_names,
    extract_district,
)


def test_catalog_is_loaded_and_contains_all_unique_neighbourhoods():
    names = curated_names("مشهد")

    assert len(names) == 177
    assert "دانشگاه" in names
    assert "سجاد" in names
    assert "سجادیه" in names


def test_duplicate_catalog_names_do_not_duplicate_extraction_entries():
    entries = DISTRICTS_BY_CITY["مشهد"]
    canonical_names = [display for _, display in entries]

    assert canonical_names.count("ایثارگران") == 1
    assert canonical_names.count("رسالت") == 1


def test_sajjad_and_sajjadieh_are_distinct():
    assert extract_district("مشهد", "محله سجاد") == "سجاد"
    assert extract_district("مشهد", "محله سجادیه") == "سجادیه"


def test_university_neighbourhood_is_recognized():
    assert extract_district("مشهد", "محله دانشگاه") == "دانشگاه"
    assert extract_district("مشهد", "دانشگاه") == "دانشگاه"


def test_university_street_is_not_mistaken_for_neighbourhood():
    assert extract_district("مشهد", "خیابان دانشگاه") is None
    assert extract_district("مشهد", "بلوار دانشگاه") is None


def test_valid_neighbourhood_after_street_reference_is_found():
    assert (
        extract_district(
            "مشهد",
            "خیابان دانشگاه، محله سجاد",
        )
        == "سجاد"
    )


def test_street_name_does_not_override_a_later_neighbourhood():
    assert (
        extract_district(
            "مشهد",
            "آپارتمان در خیابان دانشگاه، محدوده سجادیه",
        )
        == "سجادیه"
    )


def test_wakilabad_spelling_variants():
    expected = "وکیل آباد"

    assert extract_district("مشهد", "وکیل آباد ۸۱") == expected
    assert extract_district("مشهد", "بلوار وکیل‌آباد") == expected
    assert extract_district("مشهد", "وکیل-آباد") == expected


def test_catalog_names_are_detectable():
    # Every official catalog name must be represented by the extractor.
    for name in curated_names("مشهد"):
        assert extract_district("مشهد", name) == name, name


def test_aliases_map_to_canonical_catalog_names():
    assert extract_district("مشهد", "آزادشهر") == "آزاد شهر"
    assert extract_district("مشهد", "احمدآباد") == "احمد آباد"
    assert extract_district("مشهد", "کوه سنگی") == "کوهسنگی"
    assert extract_district("مشهد", "طوس") == "توس"


def test_unknown_city_and_empty_text():
    assert extract_district("تهران", "محله سجاد") is None
    assert extract_district("مشهد", None, "", "   ") is None


def test_earliest_match_wins_and_longer_match_wins_at_same_position():
    assert extract_district("مشهد", "سجاد و سجادیه") == "سجاد"
    assert extract_district("مشهد", "شهید کاوه") == "شهید کاوه"
