// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as faModule from "@/i18n/messages/fa";
import type { Messages } from "@/i18n/messages/types";
import { errorText } from "@/lib/errorText";
import { formatToman } from "@/lib/format";
import type { ListingRow } from "@/lib/listingTypes";
import type { VocabMap } from "@/lib/propertyTypes";
import { ListingsTable } from "./ListingsTable";

const { refresh, replace } = vi.hoisted(() => ({ refresh: vi.fn(), replace: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh, replace }) }));

const mod = faModule as unknown as Record<string, unknown>;
const t = (mod.default ?? mod.fa) as Messages;
if (!t) throw new Error("cannot find the fa messages export in @/i18n/messages/fa");
const l = t.listings;

const vocab = {
  deal_types: [{ key: "sale", fa: "فروش", en: "Sale" }],
} as unknown as VocabMap;

function makeRow(over: Partial<ListingRow> = {}): ListingRow {
  return {
    id: "11111111-1111-4111-8111-111111111111",
    source: "divar",
    external_id: "https://divar.ir/v/abc",
    url: "https://divar.ir/v/abc",
    title: "آپارتمان ۸۰ متری",
    owner_name: null,
    owner_phone: null,
    address: null,
    city_id: null,
    district: null,
    deal_type: null,
    property_types: [],
    price_total: null,
    deposit: null,
    monthly_rent: null,
    posted_at: null,
    is_gone: false,
    status: "new",
    converted_property_id: null,
    assigned_user_id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
    assigned_user_name: "Advisor A",
    is_pinned: false,
    ...over,
  } as unknown as ListingRow;
}

const fetchMock = vi.fn();

function historyResponse(events: unknown[] = []) {
  return { ok: true, status: 200, json: async () => events };
}

function renderTable(
  rows: ListingRow[],
  options: { isManager?: boolean; users?: { id: string; full_name: string; role: "manager" | "advisor"; is_active: boolean }[] } = {},
) {
  return render(<ListingsTable rows={rows} vocab={vocab} locale="fa" t={t} {...options} />);
}

beforeEach(() => {
  refresh.mockReset();
  replace.mockReset();
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
  fetchMock.mockImplementation(async (url: string) => {
    if (String(url).endsWith("/history")) return historyResponse();
    return { ok: false, status: 404, json: async () => ({}) };
  });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("ListingsTable rendering", () => {
  it("shows the localized source badge and a safe link to the original ad", async () => {
    renderTable([makeRow()]);
    expect(screen.getByText(t.listings.collected.sources.divar)).toBeTruthy();
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: l.showDetails }));
    const link = await screen.findByRole("link", { name: l.viewOriginal });
    expect(link.getAttribute("href")).toBe("https://divar.ir/v/abc");
    expect(link.getAttribute("target")).toBe("_blank");
    expect(link.getAttribute("rel")).toContain("noreferrer");
    expect(link.getAttribute("rel")).toContain("noopener");
  });

  it("shows owner name and phone inside the in-page detail panel", async () => {
    renderTable([makeRow({ owner_name: "آقای احمدی", owner_phone: "09121112233" })]);
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: l.showDetails }));
    expect(await screen.findByText("آقای احمدی")).toBeTruthy();
    expect(screen.getByText("09121112233")).toBeTruthy();
    expect(screen.getByText(l.fields.builtArea)).toBeTruthy();
  });

  it("formats the price on the card", () => {
    renderTable([makeRow({ price_total: 5_000_000_000 })]);
    expect(screen.getByText(formatToman(5_000_000_000, "fa", t.files.units))).toBeTruthy();
  });

  it("new rows have dismiss and convert buttons", () => {
    renderTable([makeRow({ status: "new" })]);
    expect(screen.getByRole("button", { name: l.dismiss })).toBeTruthy();
    expect(screen.getByRole("button", { name: l.convert })).toBeTruthy();
  });

  it("converted rows link to the created file and have no action buttons", () => {
    renderTable([makeRow({ status: "converted", converted_property_id: "abc-123" })]);
    const link = screen.getByRole("link", { name: l.openFile });
    expect(link.getAttribute("href")).toBe("/fa/files/abc-123");
    expect(screen.queryByRole("button", { name: l.dismiss })).toBeNull();
    expect(screen.queryByRole("button", { name: l.convert })).toBeNull();
  });

  it("dismissed rows have no action buttons", () => {
    renderTable([makeRow({ status: "dismissed" })]);
    expect(screen.queryByRole("button", { name: l.dismiss })).toBeNull();
    expect(screen.queryByRole("button", { name: l.convert })).toBeNull();
  });
});

describe("ListingsTable personal pin", () => {
  it("pins and unpins only from the advisor inbox", async () => {
    fetchMock.mockImplementation(async (url: string) => {
      if (String(url).endsWith("/history")) return historyResponse();
      return { ok: true, status: 200 };
    });
    const row = makeRow();
    renderTable([row]);
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: l.pin }));
    await waitFor(() => expect(refresh).toHaveBeenCalledTimes(1));
    expect(fetchMock.mock.calls[0][0]).toBe(`/api/listings/${row.id}/pin`);
    expect(fetchMock.mock.calls[0][1].method).toBe("POST");

    fetchMock.mockClear();
    refresh.mockClear();
    cleanup();
    renderTable([makeRow({ is_pinned: true })]);
    await user.click(screen.getByRole("button", { name: l.unpin }));
    await waitFor(() => expect(refresh).toHaveBeenCalledTimes(1));
    expect(fetchMock.mock.calls[0][0]).toBe(`/api/listings/${row.id}/unpin`);
  });

  it("does not offer personal pin controls to managers", () => {
    renderTable([makeRow()], { isManager: true });
    expect(screen.queryByRole("button", { name: l.pin })).toBeNull();
  });
});

describe("ListingsTable dismiss", () => {
  it("POSTs to the dismiss route and refreshes", async () => {
    fetchMock.mockImplementation(async (url: string) => {
      if (String(url).endsWith("/history")) return historyResponse();
      return { ok: true, status: 200 };
    });
    const row = makeRow();
    renderTable([row]);
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: l.dismiss }));
    await user.type(screen.getByLabelText(l.dismissReasonLabel), "Not suitable for this agency");
    await user.click(screen.getByRole("button", { name: l.confirmDismiss }));
    await waitFor(() => expect(refresh).toHaveBeenCalledTimes(1));
    expect(fetchMock.mock.calls[0][0]).toBe(`/api/listings/${row.id}/dismiss`);
    expect(fetchMock.mock.calls[0][1].method).toBe("POST");
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ reason: "Not suitable for this agency" });
  });

  it("redirects to login on 401", async () => {
    fetchMock.mockImplementation(async (url: string) => {
      if (String(url).endsWith("/history")) return historyResponse();
      return { ok: false, status: 401, json: async () => ({}) };
    });
    renderTable([makeRow()]);
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: l.dismiss }));
    await user.type(screen.getByLabelText(l.dismissReasonLabel), "Reason");
    await user.click(screen.getByRole("button", { name: l.confirmDismiss }));
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/fa/login"));
    expect(refresh).not.toHaveBeenCalled();
  });

  it("bulk-dismisses every selected row with one shared reason", async () => {
    fetchMock.mockImplementation(async (url: string) => {
      if (String(url).endsWith("/history")) return historyResponse();
      return { ok: true, status: 200 };
    });
    const rows = [makeRow(), makeRow({ id: "22222222-2222-4222-8222-222222222222", title: "آگهی دوم" })];
    renderTable(rows);
    const user = userEvent.setup();
    await user.click(screen.getByRole("checkbox", { name: l.selectAll }));
    await user.click(screen.getByRole("button", { name: l.bulkDismiss }));
    await user.type(screen.getByLabelText(l.dismissReasonLabel), "Bulk reason");
    await user.click(screen.getByRole("button", { name: l.confirmDismiss }));
    await waitFor(() => expect(refresh).toHaveBeenCalledTimes(1));
    const dismissCalls = fetchMock.mock.calls.filter(([url]) => String(url).endsWith("/dismiss"));
    expect(dismissCalls.length).toBe(2);
    expect(JSON.parse(dismissCalls[0][1].body)).toEqual({ reason: "Bulk reason" });
    expect(JSON.parse(dismissCalls[1][1].body)).toEqual({ reason: "Bulk reason" });
  });
});

describe("ListingsTable convert", () => {
  it("opens the convert form and blocks submit without deal type and city", async () => {
    const user = userEvent.setup();
    renderTable([makeRow({ deal_type: null, city_id: null })]);
    await user.click(screen.getByRole("button", { name: l.convert }));
    await user.click(screen.getByRole("button", { name: l.convertConfirm }));
    expect((await screen.findByRole("alert")).textContent).toBe(l.convertMissing);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("searches and selects a city, then submits its internal ID", async () => {
    const city = {
      id: 5,
      code: "514",
      name: "مشهد",
      province_id: 1,
      province_name: "خراسان رضوی",
    };
    fetchMock.mockImplementation(async (url: string, options?: RequestInit) => {
      if (String(url).startsWith("/api/geo/cities?")) {
        return { ok: true, json: async () => [city] };
      }
      if (String(url) === `/api/listings/${rowId}/convert`) {
        return { ok: true, status: 201 };
      }
      return { ok: false, status: 404, json: async () => ({}) };
    });

    const user = userEvent.setup();
    const row = makeRow({ deal_type: null, city_id: null });
    const rowId = row.id;
    renderTable([row]);

    await user.click(screen.getByRole("button", { name: l.convert }));
    await user.selectOptions(screen.getByLabelText(l.dealTypeLabel), "sale");
    await user.type(screen.getByLabelText(l.cityIdLabel), "مشهد");
    await user.click(await screen.findByRole("option", { name: /مشهد/ }));
    await user.click(screen.getByRole("button", { name: l.convertConfirm }));

    await waitFor(() => expect(refresh).toHaveBeenCalledTimes(1));
    const convertCall = fetchMock.mock.calls.find(
      ([url]) => url === `/api/listings/${row.id}/convert`,
    );
    expect(convertCall).toBeTruthy();
    expect(JSON.parse(convertCall![1].body)).toEqual({ deal_type: "sale", city_id: 5 });
    expect(screen.queryByLabelText(l.dealTypeLabel)).toBeNull();
  });

  it("shows the mapped error text when the server rejects", async () => {
    fetchMock.mockResolvedValue({
      ok: false,
      status: 409,
      json: async () => ({ error: { code: "some_server_code" } }),
    });
    const user = userEvent.setup();
    renderTable([makeRow({ deal_type: "sale", city_id: 5 })]);
    await user.click(screen.getByRole("button", { name: l.convert }));
    await user.click(screen.getByRole("button", { name: l.convertConfirm }));
    expect((await screen.findByRole("alert")).textContent).toBe(
      errorText(t, "some_server_code"),
    );
    expect(refresh).not.toHaveBeenCalled();
  });

  it("shows the unavailable text when the network fails", async () => {
    fetchMock.mockRejectedValue(new Error("network down"));
    const user = userEvent.setup();
    renderTable([makeRow({ deal_type: "sale", city_id: 5 })]);
    await user.click(screen.getByRole("button", { name: l.convert }));
    await user.click(screen.getByRole("button", { name: l.convertConfirm }));
    expect((await screen.findByRole("alert")).textContent).toBe(errorText(t, "unavailable"));
  });
});


describe("ListingsTable assignment and history", () => {
  it("shows a Manager assignment control and posts the selected responsible user", async () => {
    fetchMock.mockImplementation(async (url: string) => {
      if (String(url).endsWith("/history")) return historyResponse();
      return { ok: true, status: 200 };
    });
    const row = makeRow();
    const nextUser = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb";
    const user = userEvent.setup();
    renderTable([row], {
      isManager: true,
      users: [
        { id: row.assigned_user_id, full_name: "Advisor A", role: "advisor", is_active: true },
        { id: nextUser, full_name: "Advisor B", role: "advisor", is_active: true },
      ],
    });
    await user.click(screen.getByRole("button", { name: l.showDetails }));
    await user.selectOptions(screen.getByLabelText(l.assignmentLabel), nextUser);
    await user.click(screen.getByRole("button", { name: l.assignButton }));
    await waitFor(() => expect(refresh).toHaveBeenCalledTimes(1));
    const assignCall = fetchMock.mock.calls.find(([url]) => String(url).endsWith("/assign"));
    expect(assignCall).toBeTruthy();
    expect(JSON.parse(assignCall![1].body)).toEqual({ assigned_user_id: nextUser });
  });

  it("loads and displays rejection history when the detail panel opens", async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      json: async () => [{
        id: "event-1",
        event_type: "rejected",
        reason: "Price is too high",
        actor: { id: "user-1", full_name: "Advisor A" },
        previous_assignee: null,
        assignee: null,
        created_at: "2026-11-30T10:00:00Z",
      }],
    });
    const user = userEvent.setup();
    renderTable([makeRow()]);
    await user.click(screen.getByRole("button", { name: l.showDetails }));
    expect(await screen.findByText(/Price is too high/)).toBeTruthy();
    expect((await screen.findAllByText(/Advisor A/)).length).toBeGreaterThanOrEqual(1);
  });
});
