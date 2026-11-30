import type { ListingRow, ListingStatus } from "@/lib/listingTypes";

export type CollectedListingRow = Omit<ListingRow, "status"> & {
  status: ListingStatus | null;
};

export type CollectedListingPage = {
  items: CollectedListingRow[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
};
