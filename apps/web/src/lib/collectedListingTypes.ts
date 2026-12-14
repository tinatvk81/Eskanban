import type { ListingRow, ListingStatus } from "@/lib/listingTypes";

export type CollectedListingRow = Omit<ListingRow, "status" | "assigned_user_id" | "assigned_user_name" | "is_pinned"> & {
  status: ListingStatus | null;
  assigned_user_id: string | null;
  assigned_user_name: string | null;
};

export type CollectedListingPage = {
  items: CollectedListingRow[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
};
