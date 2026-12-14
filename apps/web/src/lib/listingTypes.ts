export type ListingStatus = "new" | "dismissed" | "converted";

export type ListingRow = {
  id: string; // listing_inbox id — this is what BFF actions use
  source: string;
  external_id: string;
  url: string;
  title: string | null;
  owner_name: string | null;
  owner_phone: string | null;
  seller_type: "private_person" | "agency" | "unknown" | null;
  province_name: string | null;
  city_name: string | null;
  location_raw: string | null;
  address: string | null;
  location_url: string | null;
  city_id: number | null;
  district: string | null;
  deal_type: string | null;
  property_types: string[];
  land_area_m2: number | string | null;
  built_area_m2: number | string | null;
  rooms: number | null;
  floor: number | null;
  total_floors: number | null;
  total_units: number | null;
  build_year: number | null;
  direction: string | null;
  is_corner: boolean | null;
  amenities: string[];
  custom_amenities: string[];
  document_type: string | null;
  document_note: string | null;
  ownership_dang: number | null;
  is_divided: boolean | null;
  deed_scope: string | null;
  ownership_kind: string | null;
  occupancy: string | null;
  vacate_date: string | null;
  price_total: number | null;
  price_per_m2: number | null;
  deposit: number | null;
  monthly_rent: number | null;
  convertible_options: Record<string, unknown>[];
  price_status: string | null;
  price_note: string | null;
  contract_end_date: string | null;
  delivery_date: string | null;
  payment_terms: string | null;
  posted_at: string | null;
  is_gone: boolean;
  status: ListingStatus;
  converted_property_id: string | null;
  assigned_user_id: string;
  assigned_user_name: string;
  is_pinned: boolean;
};

export type ListingPage = {
  items: ListingRow[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
};

export type ListingUserOption = { id: string; full_name: string; role: "manager" | "advisor"; is_active: boolean };
