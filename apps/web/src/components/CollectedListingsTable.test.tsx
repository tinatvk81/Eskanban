// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as faModule from "@/i18n/messages/fa";
import type { Messages } from "@/i18n/messages/types";
import { errorText } from "@/lib/errorText";
import { formatToman } from "@/lib/format";
import type { CollectedListingRow } from "@/lib/collectedListingTypes";
import { CollectedListingsTable } from "./CollectedListingsTable";

const { refresh, replace } = vi.hoisted(() => ({
  refresh: vi.fn(),
  replace: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ refresh, replace }),
}));

const mod = faModule as unknown as Record<string, unknown>;
const t = (mod.default ?? mod.fa) as Messages;
if (!t) throw new Error("cannot find the fa messages export");
const l = t.listings;
const c = l.collected;

function makeRow(over: Partial<CollectedListingRow> = {}): CollectedListingRow {
  return {
    id: "11111111-1111-4111-8111-111111111111",
    source: "divar",
    external_id: "external-123",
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
    status: null,
    converted_property_id: null,
    assigned_user_id: null,
    assigned_user_name: null,
    ...over,
  } as unknown as CollectedListingRow;
}

const fetchMock = vi.fn();

function renderTable(rows: CollectedListingRow[]) {
  return render(
    <CollectedListingsTable rows={rows} locale="fa" t={t} />,
  );
}

beforeEach(() => {
  refresh.mockReset();
  replace.mockReset();
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("CollectedListingsTable rendering", () => {
  it("shows source, original link and title", () => {
    renderTable([makeRow()]);

    expect(screen.getByText("divar")).toBeTruthy();
    expect(screen.getByText("آپارتمان ۸۰ متری")).toBeTruthy();

    const link = screen.getByRole("link", { name: l.viewOriginal });
    expect(link.getAttribute("href")).toBe("https://divar.ir/v/abc");
    expect(link.getAttribute("target")).toBe("_blank");
    expect(link.getAttribute("rel")).toContain("noopener");
    expect(link.getAttribute("rel")).toContain("noreferrer");
  });

  it("shows owner details and formats total price", () => {
    renderTable([
      makeRow({
        owner_name: "آقای احمدی",
        owner_phone: "09121112233",
        price_total: 5_000_000_000,
      }),
    ]);

    expect(screen.getByText("آقای احمدی")).toBeTruthy();
    expect(screen.getByText("09121112233")).toBeTruthy();
    expect(
      screen.getByText(formatToman(5_000_000_000, "fa", t.files.units)),
    ).toBeTruthy();
  });

  it("uses monthly rent when total price is unavailable", () => {
    renderTable([makeRow({ monthly_rent: 15_000_000 })]);

    expect(
      screen.getByText(formatToman(15_000_000, "fa", t.files.units)),
    ).toBeTruthy();
  });

  it("shows gone marker and adopt action for a listing not in inbox", () => {
    renderTable([makeRow({ is_gone: true })]);

    expect(screen.getByText(c.notInInbox)).toBeTruthy();
    expect(screen.getByText(c.gone)).toBeTruthy();
    expect(screen.getByRole("button", { name: c.adopt })).toBeTruthy();
  });

  it("shows already-added state without an adopt button", () => {
    renderTable([makeRow({ status: "new" })]);

    expect(screen.getByText(c.alreadyAdded)).toBeTruthy();
    expect(screen.queryByRole("button", { name: c.adopt })).toBeNull();
  });

  it("links converted listings to their property file", () => {
    renderTable([
      makeRow({
        status: "converted",
        converted_property_id: "abc-123",
      }),
    ]);

    expect(
      screen.getByRole("link", { name: l.openFile }).getAttribute("href"),
    ).toBe("/fa/files/abc-123");
  });
});

describe("CollectedListingsTable adopt", () => {
  it("POSTs to the adopt endpoint and refreshes after success", async () => {
    fetchMock.mockResolvedValue({ ok: true, status: 201 });
    const row = makeRow();
    renderTable([row]);

    await userEvent.setup().click(
      screen.getByRole("button", { name: c.adopt }),
    );

    await waitFor(() => expect(refresh).toHaveBeenCalledTimes(1));
    expect(fetchMock).toHaveBeenCalledWith(
      `/api/listings/collected/${row.id}/adopt`,
      { method: "POST" },
    );
  });

  it("redirects to login when the session has expired", async () => {
    fetchMock.mockResolvedValue({
      ok: false,
      status: 401,
      json: async () => ({}),
    });
    renderTable([makeRow()]);

    await userEvent.setup().click(
      screen.getByRole("button", { name: c.adopt }),
    );

    await waitFor(() => expect(replace).toHaveBeenCalledWith("/fa/login"));
    expect(refresh).not.toHaveBeenCalled();
  });

  it("shows the mapped server error when adopt fails", async () => {
    fetchMock.mockResolvedValue({
      ok: false,
      status: 409,
      json: async () => ({ error: { code: "some_server_code" } }),
    });
    renderTable([makeRow()]);

    await userEvent.setup().click(
      screen.getByRole("button", { name: c.adopt }),
    );

    expect((await screen.findByRole("alert")).textContent).toContain(
      errorText(t, "some_server_code"),
    );
    expect(refresh).not.toHaveBeenCalled();
  });

  it("shows unavailable when the network request fails", async () => {
    fetchMock.mockRejectedValue(new Error("network down"));
    renderTable([makeRow()]);

    await userEvent.setup().click(
      screen.getByRole("button", { name: c.adopt }),
    );

    expect((await screen.findByRole("alert")).textContent).toContain(
      errorText(t, "unavailable"),
    );
  });

  it("disables adopt buttons while a request is pending", async () => {
    let resolveRequest!: (value: { ok: boolean; status: number }) => void;
    fetchMock.mockReturnValue(
      new Promise((resolve) => {
        resolveRequest = resolve;
      }),
    );

    renderTable([
      makeRow(),
      makeRow({ id: "22222222-2222-4222-8222-222222222222" }),
    ]);

    const buttons = screen.getAllByRole("button", { name: c.adopt });
    await userEvent.setup().click(buttons[0]);

    await waitFor(() => {
      for (const button of buttons) expect((button as HTMLButtonElement).disabled).toBe(true);
    });

    resolveRequest({ ok: true, status: 201 });
    await waitFor(() => expect(refresh).toHaveBeenCalledTimes(1));
  });
});
