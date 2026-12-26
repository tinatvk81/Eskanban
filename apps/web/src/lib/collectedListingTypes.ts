import type { ListingRow, ListingStatus } from "@/lib/listingTypes";

export type CollectedListingRow = Omit<ListingRow, "status" | "assigned_user_id" | "assigned_user_name" | "is_pinned"> & {
  status: ListingStatus | null;
  assigned_user_id: string | null;
  assigned_user_name: string | null;
  // Personal state of the current user only (from the collected catalogue API).
  is_pinned: boolean;
  already_added: boolean;
  property_id: string | null;
  note: string | null;
};

export type CollectedListingPage = {
  items: CollectedListingRow[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
};
