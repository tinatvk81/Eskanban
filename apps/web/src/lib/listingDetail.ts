import type { Locale } from "@/i18n/config";
import type { Messages } from "@/i18n/messages/types";
import { formatToman, labelOf } from "@/lib/format";
import type { ListingRow } from "@/lib/listingTypes";
import type { VocabMap } from "@/lib/propertyTypes";

/** The listing fields shown in the in-app detail view (inbox rows and
 * collected-catalogue cards share the same source record shape). */
export type ListingDetailRow = Omit<
  ListingRow,
  "status" | "assigned_user_id" | "assigned_user_name" | "is_pinned"
>;

type DetailGroup = { title: string; rows: Array<[string, string]> };

export function detailGroups(
  row: ListingDetailRow,
  vocab: VocabMap,
  locale: Locale,
  t: Messages,
): DetailGroup[] {
  const l = t.listings;
  const f = l.fields;
  const c = l.collected;
  const dash = "—";
  const boolText = (value: boolean | null | undefined) =>
    value === null || value === undefined ? dash : value ? l.yes : l.no;
  const dateText = (value: string | null) => {
    if (!value) return dash;
    const parsed = new Date(value);
    return Number.isNaN(parsed.getTime())
      ? value
      : parsed.toLocaleDateString(locale === "fa" ? "fa-IR" : "en-GB");
  };
  const dateTimeText = (value: string | null) => {
    if (!value) return dash;
    const parsed = new Date(value);
    return Number.isNaN(parsed.getTime())
      ? value
      : parsed.toLocaleString(locale === "fa" ? "fa-IR" : "en-GB");
  };
  const typesText = (keys: string[] | undefined, group?: VocabMap[string]) =>
    keys && keys.length ? keys.map((key) => labelOf(group, key, locale)).join("، ") : dash;
  const listText = (items: string[] | undefined) =>
    items && items.length ? items.join("، ") : dash;
  const sellerText =
    row.seller_type === "private_person" ? c.privatePerson
      : row.seller_type === "agency" ? c.agency
        : row.seller_type === "unknown" ? c.unknownSeller
          : dash;
  const numberText = (value: number | string | null) =>
    value === null || value === "" ? dash : String(value);

  return [
    {
      title: f.general,
      rows: [
        [f.dealType, row.deal_type ? labelOf(vocab.deal_types, row.deal_type, locale) : dash],
        [f.propertyTypes, typesText(row.property_types, vocab.property_types)],
        [f.postedAt, dateTimeText(row.posted_at)],
        [f.sellerType, sellerText],
      ],
    },
    {
      title: f.specs,
      rows: [
        [f.landArea, numberText(row.land_area_m2)],
        [f.builtArea, numberText(row.built_area_m2)],
        [f.rooms, row.rooms === null ? dash : String(row.rooms)],
        [f.floor, row.floor === null ? dash : String(row.floor)],
        [f.totalFloors, row.total_floors === null ? dash : String(row.total_floors)],
        [f.totalUnits, row.total_units === null ? dash : String(row.total_units)],
        [f.buildYear, row.build_year === null ? dash : String(row.build_year)],
        [f.direction, row.direction ?? dash],
        [f.isCorner, boolText(row.is_corner)],
      ],
    },
    {
      title: f.ownership,
      rows: [
        [f.documentType, row.document_type ? labelOf(vocab.document_types, row.document_type, locale) : dash],
        [f.documentNote, row.document_note ?? dash],
        [f.ownershipDang, row.ownership_dang === null ? dash : String(row.ownership_dang)],
        [f.isDivided, boolText(row.is_divided)],
        [f.deedScope, row.deed_scope ? labelOf(vocab.deed_scopes, row.deed_scope, locale) : dash],
        [f.ownershipKind, row.ownership_kind ? labelOf(vocab.ownership_kinds, row.ownership_kind, locale) : dash],
      ],
    },
    {
      title: f.ownerGroup,
      rows: [
        [l.columns.owner, row.owner_name ?? dash],
        [f.phone, row.owner_phone ?? dash],
      ],
    },
    {
      title: f.location,
      rows: [
        [f.province, row.province_name ?? dash],
        [f.city, row.city_name ?? dash],
        [f.district, row.district ?? dash],
        [f.address, row.address ?? dash],
        [f.locationRaw, row.location_raw ?? dash],
      ],
    },
    {
      title: f.pricing,
      rows: [
        [f.priceTotal, row.price_total ? formatToman(row.price_total, locale, t.files.units) : dash],
        [f.pricePerM2, row.price_per_m2 ? formatToman(row.price_per_m2, locale, t.files.units) : dash],
        [f.deposit, row.deposit ? formatToman(row.deposit, locale, t.files.units) : dash],
        [f.monthlyRent, row.monthly_rent ? formatToman(row.monthly_rent, locale, t.files.units) : dash],
        [f.priceStatus, row.price_status ? labelOf(vocab.price_statuses, row.price_status, locale) : dash],
        [f.priceNote, row.price_note ?? dash],
        [f.paymentTerms, row.payment_terms ?? dash],
      ],
    },
    {
      title: f.other,
      rows: [
        [f.occupancy, row.occupancy ?? dash],
        [f.vacateDate, dateText(row.vacate_date)],
        [f.contractEndDate, dateText(row.contract_end_date)],
        [f.deliveryDate, dateText(row.delivery_date)],
        [f.amenities, listText(row.amenities)],
        [f.customAmenities, listText(row.custom_amenities)],
      ],
    },
  ];
}
