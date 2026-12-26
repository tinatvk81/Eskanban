// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as faModule from "@/i18n/messages/fa";
import type { Messages } from "@/i18n/messages/types";
import type { CollectedListingRow } from "@/lib/collectedListingTypes";
import type { VocabMap } from "@/lib/propertyTypes";
import { CollectedCatalogue } from "./CollectedCatalogue";

const { refresh, replace } = vi.hoisted(() => ({ refresh: vi.fn(), replace: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh, replace }) }));

const mod = faModule as unknown as Record<string, unknown>;
const t = (mod.default ?? mod.fa) as Messages;
if (!t) throw new Error("cannot find the fa messages export in @/i18n/messages/fa");
const c = t.listings.collected;

const vocab: VocabMap = {
  deal_types: [
    { key: "sale", fa: "فروش", en: "Sale" },
    { key: "rent", fa: "اجاره", en: "Rent" },
  ],
};

function makeRow(overrides: Partial<CollectedListingRow> = {}): CollectedListingRow {
  return {
    id: "11111111-2222-4333-8444-555555555555",
    source: "divar",
    external_id: "ext-1",
    url: "https://divar.com/v/abc",
    title: "آپارتمان ۸۰ متری",
    owner_name: null,
    owner_phone: null,
    seller_type: null,
    province_name: "خراسان رضوی",
    city_name: "مشهد",
    location_raw: null,
    address: null,
    location_url: null,
    city_id: 9,
    district: "وکیل‌آباد",
    deal_type: "sale",
    property_types: ["apartment"],
    land_area_m2: null,
    built_area_m2: 80,
    rooms: 2,
    floor: null,
    total_floors: null,
    total_units: null,
    build_year: null,
    direction: null,
    is_corner: null,
    amenities: [],
    custom_amenities: [],
    document_type: null,
    document_note: null,
    ownership_dang: null,
    is_divided: null,
    deed_scope: null,
    ownership_kind: null,
    occupancy: null,
    vacate_date: null,
    price_total: 5_000_000_000,
    price_per_m2: null,
    deposit: null,
    monthly_rent: null,
    convertible_options: [],
    price_status: "numeric",
    price_note: null,
    contract_end_date: null,
    delivery_date: null,
    payment_terms: null,
    posted_at: null,
    is_gone: false,
    status: null,
    converted_property_id: null,
    assigned_user_id: null,
    assigned_user_name: null,
    is_pinned: false,
    already_added: false,
    property_id: null,
    note: null,
    ...overrides,
  };
}

function fetchMock(handler: (url: string, body: unknown) => { status: number; payload?: unknown }) {
  const fn = vi.fn(async (url: string | URL | Request, init?: RequestInit) => {
    const body = init?.body ? JSON.parse(String(init.body)) : undefined;
    const result = handler(String(url), body);
    return new Response(JSON.stringify(result.payload ?? {}), {
      status: result.status,
      headers: { "Content-Type": "application/json" },
    });
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

beforeEach(() => {
  refresh.mockReset();
  replace.mockReset();
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("CollectedCatalogue", () => {
  it("renders actual API items with source, price and the original listing link", () => {
    render(<CollectedCatalogue rows={[makeRow()]} vocab={vocab} locale="fa" t={t} />);

    expect(screen.getByText("آپارتمان ۸۰ متری")).toBeTruthy();
    expect(screen.getByText(c.sources.divar)).toBeTruthy();
    const link = screen.getByRole("link", { name: t.listings.viewOriginal });
    expect(link.getAttribute("href")).toBe("https://divar.com/v/abc");
    expect(link.getAttribute("target")).toBe("_blank");
  });

  it("shows the pin state and toggles it with the collected pin endpoint only", async () => {
    const user = userEvent.setup();
    const fetchFn = fetchMock((url) => {
      expect(url).toBe("/api/listings/collected/11111111-2222-4333-8444-555555555555/pin");
      return { status: 200, payload: { pinned: true } };
    });

    render(<CollectedCatalogue rows={[makeRow()]} vocab={vocab} locale="fa" t={t} />);
    const pinButton = screen.getByRole("button", { name: c.pin });
    await user.click(pinButton);

    await waitFor(() => {
      expect(screen.getByRole("button", { name: c.unpin })).toBeTruthy();
    });
    expect(fetchFn).toHaveBeenCalledTimes(1);
    // Only the local UI state changed; no inbox endpoint was called.
    expect(fetchFn.mock.calls.every((call) => String(call[0]).includes("/collected/"))).toBe(true);
  });

  it("unpins an already pinned card with the collected unpin endpoint", async () => {
    const user = userEvent.setup();
    const fetchFn = fetchMock((url) => {
      expect(url).toBe("/api/listings/collected/11111111-2222-4333-8444-555555555555/unpin");
      return { status: 200, payload: { pinned: false } };
    });

    render(<CollectedCatalogue rows={[makeRow({ is_pinned: true })]} vocab={vocab} locale="fa" t={t} />);
    await user.click(screen.getByRole("button", { name: c.unpin }));

    await waitFor(() => {
      expect(screen.getByRole("button", { name: c.pin })).toBeTruthy();
    });
    expect(fetchFn).toHaveBeenCalledTimes(1);
  });

  it("hide removes only the local card after confirmation", async () => {
    const user = userEvent.setup();
    vi.stubGlobal("confirm", vi.fn(() => true));
    const fetchFn = fetchMock((url) => {
      expect(url).toBe("/api/listings/collected/11111111-2222-4333-8444-555555555555/hide");
      return { status: 200, payload: { hidden: true } };
    });

    render(<CollectedCatalogue rows={[makeRow(), makeRow({
      id: "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee",
      external_id: "ext-2",
      url: "https://divar.com/v/def",
      title: "خانه ویلایی",
    })]} vocab={vocab} locale="fa" t={t} />);

    const hideButtons = screen.getAllByRole("button", { name: c.hideButton });
    await user.click(hideButtons[0]);

    await waitFor(() => {
      expect(screen.queryByText("آپارتمان ۸۰ متری")).toBeNull();
    });
    expect(screen.getByText("خانه ویلایی")).toBeTruthy();
    expect(fetchFn).toHaveBeenCalledTimes(1);
  });

  it("an already-added card is disabled, labelled and links to the property file", () => {
    render(
      <CollectedCatalogue
        rows={[makeRow({ already_added: true, property_id: "99999999-8888-4777-8666-555555555555" })]}
        vocab={vocab}
        locale="fa"
        t={t}
      />,
    );

    expect(screen.getByTestId("already-added")).toBeTruthy();
    expect(screen.getByText(c.addedToFiles)).toBeTruthy();
    expect(screen.queryByRole("button", { name: c.addToProperty })).toBeNull();
    const fileLink = screen.getByRole("link", { name: c.viewFile });
    expect(fileLink.getAttribute("href")).toBe("/fa/files/99999999-8888-4777-8666-555555555555");
  });

  it("a conflict response is rendered as already added", async () => {
    const user = userEvent.setup();
    fetchMock(() => ({ status: 409, payload: { error: { code: "listing_already_added", message: "x" } } }));

    render(<CollectedCatalogue rows={[makeRow()]} vocab={vocab} locale="fa" t={t} />);
    await user.click(screen.getByRole("button", { name: c.addToProperty }));

    await waitFor(() => {
      expect(screen.getByTestId("already-added")).toBeTruthy();
    });
    expect(screen.queryByRole("button", { name: c.addToProperty })).toBeNull();
  });

  it("a successful add updates the card without a page reload", async () => {
    const user = userEvent.setup();
    const fetchFn = fetchMock((url) => {
      expect(url).toBe("/api/listings/collected/11111111-2222-4333-8444-555555555555/add-to-property");
      return { status: 201, payload: { property_id: "77777777-6666-4777-8666-555555555555" } };
    });

    render(<CollectedCatalogue rows={[makeRow()]} vocab={vocab} locale="fa" t={t} />);
    await user.click(screen.getByRole("button", { name: c.addToProperty }));

    await waitFor(() => {
      expect(screen.getByTestId("already-added")).toBeTruthy();
    });
    expect(fetchFn).toHaveBeenCalledTimes(1);
    expect(refresh).toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: c.addToProperty })).toBeNull();
  });

  it("a listing missing required values opens the inline city/deal-type form", async () => {
    const user = userEvent.setup();
    const fetchFn = fetchMock(() => ({
      status: 422,
      payload: { error: { code: "missing_property_values", message: "missing required values: city_id" } },
    }));

    render(
      <CollectedCatalogue
        rows={[makeRow({ city_id: null, deal_type: null })]}
        vocab={vocab}
        locale="fa"
        t={t}
      />,
    );

    // The card notices the missing values client-side and opens the form
    // instead of firing a doomed request.
    await user.click(screen.getByRole("button", { name: c.addToProperty }));
    expect(screen.getByText(c.missingValues)).toBeTruthy();
    // The inline form appears with the deal-type select; no partial add happened.
    expect(screen.getByText(t.listings.dealTypeLabel)).toBeTruthy();
    expect(screen.queryByTestId("already-added")).toBeNull();
    expect(refresh).not.toHaveBeenCalled();
    expect(fetchFn).not.toHaveBeenCalled();
  });

  it("an empty catalogue renders the real empty state", () => {
    render(<CollectedCatalogue rows={[]} vocab={vocab} locale="fa" t={t} />);
    expect(screen.getByTestId("collected-empty")).toBeTruthy();
    expect(screen.getByText(c.empty)).toBeTruthy();
    expect(screen.queryByTestId("collected-card")).toBeNull();
  });
});
