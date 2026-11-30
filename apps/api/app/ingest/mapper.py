from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from app.domain import vocab
from app.ingest.contracts import FieldEvidence, NormalizedListing, RawListing

_SOURCE_KEY_RE = re.compile(r"^[a-z0-9_]{2,30}$")
_PERSIAN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_BIGINT_MAX = 9_223_372_036_854_775_807
_INTEGER_MAX = 2_147_483_647
_PRICE_STATUSES = {"numeric", "negotiable", "undisclosed", "unknown"}
_SELLER_TYPES = {"private_person", "agency", "unknown"}

_TEXT_LIMITS = {
    "title": 255,
    "owner_name": 120,
    "owner_phone": 32,
    "seller_type": 20,
    "province_name": 100,
    "city_name": 100,
    "location_raw": 500,
    "address": 255,
    "location_url": 500,
    "district": 80,
    "deal_type": 20,
    "direction": 10,
    "document_type": 20,
    "document_note": 200,
    "deed_scope": 20,
    "ownership_kind": 10,
    "occupancy": 20,
    "price_status": 20,
    "price_note": 500,
    "payment_terms": 1000,
}

# Only these source fields may have evidence rows. Internal Property workflow fields are excluded.
_EVIDENCE_FIELDS = set(_TEXT_LIMITS) | {
    "city_id",
    "property_types",
    "land_area_m2",
    "built_area_m2",
    "rooms",
    "floor",
    "total_floors",
    "total_units",
    "build_year",
    "is_corner",
    "amenities",
    "custom_amenities",
    "ownership_dang",
    "is_divided",
    "vacate_date",
    "price_total",
    "price_per_m2",
    "deposit",
    "monthly_rent",
    "convertible_options",
    "contract_end_date",
    "delivery_date",
    "posted_at",
}


def _text(value: object, key: str, limit: int) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{key} must be a string or None")
    value = value.strip()
    if not value:
        return None
    if len(value) > limit:
        raise ValueError(f"{key} exceeds the {limit}-character limit")
    return value


def _required_text(raw: Mapping[str, object], key: str, limit: int) -> str:
    value = _text(raw.get(key), key, limit)
    if value is None:
        raise ValueError(f"{key} is required and must be a non-empty string")
    return value


def _integer(
    value: object, key: str, *, maximum: int = _BIGINT_MAX, minimum: int = 0
) -> int | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValueError(f"{key} must be an integer")
    if isinstance(value, int):
        number = value
    elif isinstance(value, str):
        normalized = (
            value.translate(_PERSIAN_DIGITS).replace(",", "").replace("٬", "").replace(" ", "")
        )
        if not normalized or not normalized.isascii() or not normalized.lstrip("-").isdigit():
            raise ValueError(f"{key} must contain an integer")
        number = int(normalized)
    else:
        raise ValueError(f"{key} must be an integer or None")
    if number < minimum or number > maximum:
        raise ValueError(f"{key} must be between {minimum} and {maximum}")
    return number


def _money(raw: Mapping[str, object], key: str) -> int | None:
    number = _integer(raw.get(key), key)
    # Zero is not a valid advertised price in this domain.
    return None if number == 0 else number


def _decimal(value: object, key: str) -> Decimal | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValueError(f"{key} must be a non-negative decimal")
    try:
        normalized = str(value).translate(_PERSIAN_DIGITS).replace(",", "").replace("٬", "").strip()
        result = Decimal(normalized)
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{key} must be a decimal number") from exc
    if (
        not result.is_finite()
        or result < 0
        or result > Decimal("1000000")
        or result.as_tuple().exponent < -2
    ):
        raise ValueError(f"{key} must be between 0 and 1000000 with at most 2 decimals")
    return result


def _date(value: object, key: str) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        raise ValueError(f"{key} must be a date, not a datetime")
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value.strip())
        except ValueError as exc:
            raise ValueError(f"{key} must use YYYY-MM-DD format") from exc
    raise ValueError(f"{key} must be a date, ISO date string, or None")


def _bool(value: object, key: str) -> bool | None:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return value
    if value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "yes", "1", "بله", "دارد"}:
            return True
        if normalized in {"false", "no", "0", "خیر", "ندارد"}:
            return False
    raise ValueError(f"{key} must be a boolean or None")


def _enum(value: object, key: str, allowed: tuple[vocab.Item, ...]) -> str | None:
    cleaned = _text(value, key, _TEXT_LIMITS.get(key, 80))
    if cleaned is not None and cleaned not in vocab.keys(allowed):
        raise ValueError(f"unknown {key}: {cleaned}")
    return cleaned


def _string_list(
    value: object, key: str, allowed: tuple[vocab.Item, ...] | None = None, limit: int = 60
) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, (list, tuple)):
        raise ValueError(f"{key} must be a list or tuple")
    result: list[str] = []
    allowed_keys = set(vocab.keys(allowed)) if allowed else None
    for item in value:
        if not isinstance(item, str):
            raise ValueError(f"{key} items must be strings")
        cleaned = item.strip()
        if not cleaned:
            continue
        if len(cleaned) > limit:
            raise ValueError(f"{key} items are limited to {limit} characters")
        if allowed_keys is not None and cleaned not in allowed_keys:
            raise ValueError(f"unknown {key} value: {cleaned}")
        if cleaned not in result:
            result.append(cleaned)
    return tuple(result)


def _convertible(value: object) -> tuple[dict[str, int], ...]:
    if value is None:
        return ()
    if not isinstance(value, (list, tuple)) or len(value) > 10:
        raise ValueError("convertible_options must be a list with at most 10 options")
    result = []
    for option in value:
        if not isinstance(option, Mapping):
            raise ValueError("each convertible option must be an object")
        deposit = _integer(option.get("deposit"), "convertible_options.deposit")
        rent = _integer(option.get("monthly_rent"), "convertible_options.monthly_rent")
        if deposit is None or rent is None:
            raise ValueError("convertible option requires deposit and monthly_rent")
        result.append({"deposit": deposit, "monthly_rent": rent})
    return tuple(result)


def _evidence(value: object) -> tuple[FieldEvidence, ...]:
    if value is None:
        return ()
    if not isinstance(value, (list, tuple)):
        raise ValueError("field_evidence must be a list")
    result = []
    for item in value:
        if not isinstance(item, Mapping):
            raise ValueError("field_evidence items must be objects")
        field_name = item.get("field_name")
        section = item.get("source_section")
        method = item.get("extraction_method")
        if not isinstance(field_name, str) or field_name not in _EVIDENCE_FIELDS:
            raise ValueError(f"unsupported evidence field: {field_name}")
        if not isinstance(section, str) or not section.strip() or len(section) > 80:
            raise ValueError("evidence source_section is required and limited to 80 characters")
        if not isinstance(method, str) or not method.strip() or len(method) > 40:
            raise ValueError("evidence extraction_method is required and limited to 40 characters")
        confidence = item.get("confidence")
        try:
            confidence_decimal = None if confidence is None else Decimal(str(confidence))
        except InvalidOperation as exc:
            raise ValueError("evidence confidence must be a decimal between 0 and 1") from exc
        if confidence_decimal is not None and not Decimal(0) <= confidence_decimal <= Decimal(1):
            raise ValueError("evidence confidence must be between 0 and 1")
        result.append(
            FieldEvidence(
                field_name, item.get("value"), section.strip(), method.strip(), confidence_decimal
            )
        )
    return tuple(result)


def map_raw_listing(source: str, raw: RawListing) -> NormalizedListing:
    """Validate source fields and produce a source-independent, DB-free record."""
    if not isinstance(source, str) or not _SOURCE_KEY_RE.fullmatch(source):
        raise ValueError("source must match ^[a-z0-9_]{2,30}$")

    deal_type = _enum(raw.get("deal_type"), "deal_type", vocab.DEAL_TYPES)
    property_types = _string_list(raw.get("property_types"), "property_types", vocab.PROPERTY_TYPES)
    amenities = _string_list(raw.get("amenities"), "amenities", vocab.AMENITIES)
    custom_amenities = _string_list(raw.get("custom_amenities"), "custom_amenities")
    seller_type = _text(raw.get("seller_type"), "seller_type", 20)
    if seller_type is not None and seller_type not in _SELLER_TYPES:
        raise ValueError(f"unknown seller_type: {seller_type}")
    price_status = _text(raw.get("price_status"), "price_status", 20)
    if price_status is not None and price_status not in _PRICE_STATUSES:
        raise ValueError(f"unknown price_status: {price_status}")

    prices = {
        key: _money(raw, key) for key in ("price_total", "price_per_m2", "deposit", "monthly_rent")
    }
    has_numeric_price = any(value is not None for value in prices.values())
    if has_numeric_price:
        if price_status not in (None, "numeric"):
            raise ValueError("price_status conflicts with numeric price fields")
        price_status = "numeric"
    elif price_status == "numeric":
        raise ValueError("numeric price_status requires at least one numeric price")
    elif price_status is None and any(key in raw for key in prices):
        price_status = "unknown"

    declared_observed = raw.get("observed_fields")
    if declared_observed is None:
        observed = frozenset(key for key in (_EVIDENCE_FIELDS | set(_TEXT_LIMITS)) if key in raw)
    else:
        if not isinstance(declared_observed, (list, tuple, set, frozenset)):
            raise ValueError("observed_fields must be a collection of field names")
        allowed_observed = _EVIDENCE_FIELDS | set(_TEXT_LIMITS) | {"url"}
        if any(
            not isinstance(key, str) or key not in allowed_observed for key in declared_observed
        ):
            raise ValueError("observed_fields contains an unsupported field")
        observed = frozenset(declared_observed)
    if any(key in observed for key in prices):
        observed |= {"price_status"}

    return NormalizedListing(
        source=source,
        external_id=_required_text(raw, "external_id", 120),
        url=_required_text(raw, "url", 500),
        title=_text(raw.get("title"), "title", 255),
        owner_name=_text(raw.get("owner_name"), "owner_name", 120),
        owner_phone=_text(raw.get("owner_phone"), "owner_phone", 32),
        seller_type=seller_type,
        province_name=_text(raw.get("province_name"), "province_name", 100),
        city_name=_text(raw.get("city_name"), "city_name", 100),
        location_raw=_text(raw.get("location_raw"), "location_raw", 500),
        address=_text(raw.get("address"), "address", 255),
        location_url=_text(raw.get("location_url"), "location_url", 500),
        city_id=_integer(raw.get("city_id"), "city_id", minimum=1, maximum=_INTEGER_MAX),
        district=_text(raw.get("district"), "district", 80),
        deal_type=deal_type,
        property_types=property_types,
        land_area_m2=_decimal(raw.get("land_area_m2"), "land_area_m2"),
        built_area_m2=_decimal(raw.get("built_area_m2"), "built_area_m2"),
        rooms=_integer(raw.get("rooms"), "rooms", maximum=100),
        floor=_integer(raw.get("floor"), "floor", minimum=-10, maximum=200),
        total_floors=_integer(raw.get("total_floors"), "total_floors", maximum=200),
        total_units=_integer(raw.get("total_units"), "total_units", maximum=2000),
        build_year=_integer(raw.get("build_year"), "build_year", minimum=1200, maximum=1600),
        direction=_enum(raw.get("direction"), "direction", vocab.DIRECTIONS),
        is_corner=_bool(raw.get("is_corner"), "is_corner"),
        amenities=amenities,
        custom_amenities=custom_amenities,
        document_type=_enum(raw.get("document_type"), "document_type", vocab.DOCUMENT_TYPES),
        document_note=_text(raw.get("document_note"), "document_note", 200),
        ownership_dang=_integer(raw.get("ownership_dang"), "ownership_dang", minimum=1, maximum=6),
        is_divided=_bool(raw.get("is_divided"), "is_divided"),
        deed_scope=_enum(raw.get("deed_scope"), "deed_scope", vocab.DEED_SCOPES),
        ownership_kind=_enum(raw.get("ownership_kind"), "ownership_kind", vocab.OWNERSHIP_KINDS),
        occupancy=_enum(raw.get("occupancy"), "occupancy", vocab.OCCUPANCY),
        vacate_date=_date(raw.get("vacate_date"), "vacate_date"),
        **prices,
        convertible_options=_convertible(raw.get("convertible_options")),
        price_status=price_status,
        price_note=_text(raw.get("price_note"), "price_note", 500),
        contract_end_date=_date(raw.get("contract_end_date"), "contract_end_date"),
        delivery_date=_date(raw.get("delivery_date"), "delivery_date"),
        payment_terms=_text(raw.get("payment_terms"), "payment_terms", 1000),
        posted_at=_date(raw.get("posted_at"), "posted_at"),
        observed_fields=observed,
        field_evidence=_evidence(raw.get("field_evidence")),
    )
