// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as faModule from "@/i18n/messages/fa";
import type { Messages } from "@/i18n/messages/types";
import { AgencyNeighborhoodExclusions } from "./AgencyNeighborhoodExclusions";

vi.mock("@/lib/collectedDistricts", () => ({
  fetchAllCollectedDistricts: vi.fn(),
}));
import { fetchAllCollectedDistricts } from "@/lib/collectedDistricts";

const mod = faModule as unknown as Record<string, unknown>;
const t = (mod.default ?? mod.fa) as Messages;
if (!t) throw new Error("cannot find the fa messages export in @/i18n/messages/fa");
const l = t.agencyNeighborhoodExclusions;

const CITY = { id: 7, name: "مشهد", province_id: 1, province_name: "خراسان رضوی", code: "514" };
const fetchMock = vi.fn();

function mockFetch(initialItems: unknown[] = []) {
  fetchMock.mockImplementation(async (url: string, init?: RequestInit) => {
    const u = String(url);

    if (u.startsWith("/api/listings/agency-neighborhood-exclusions")) {
      if (init?.method === "PUT") {
        const body = JSON.parse(init.body as string) as { items: Array<Record<string, unknown>> };
        return {
          ok: true,
          json: async () => ({ items: body.items.map((item) => ({ ...item, city_name: CITY.name })) }),
        };
      }
      return { ok: true, json: async () => ({ items: initialItems }) };
    }

    if (u.startsWith("/api/geo/cities/")) {
      return { ok: true, json: async () => CITY };
    }

    if (u.startsWith("/api/geo/cities?")) {
      return { ok: true, json: async () => [CITY] };
    }

    return { ok: false, status: 404, json: async () => ({}) };
  });
}

async function selectCity(user: ReturnType<typeof userEvent.setup>) {
  const cityInput = screen.getByPlaceholderText(l.cityPlaceholder);
  await user.type(cityInput, "مشهد");
  const option = await screen.findByRole("option", { name: /مشهد/ }, { timeout: 3000 });
  await user.click(option);
}

function committedNames(container: HTMLElement) {
  return Array.from(container.querySelectorAll(".neighborhood-rule__name")).map(
    (el) => el.textContent,
  );
}

beforeEach(() => {
  fetchMock.mockReset();
  vi.mocked(fetchAllCollectedDistricts).mockReset();
  vi.mocked(fetchAllCollectedDistricts).mockResolvedValue(["هاشمیه", "هنرستان"]);
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("AgencyNeighborhoodExclusions", () => {
  it("loads existing bans on mount", async () => {
    mockFetch([{ city_id: 7, city_name: "مشهد", district: "هاشمیه" }]);
    const { container } = render(<AgencyNeighborhoodExclusions messages={l} />);
    await waitFor(() => expect(committedNames(container)).toEqual(["هاشمیه"]));
  });

  it("adds a district immediately on pick, with no Include/Exclude toggle shown", async () => {
    mockFetch([]);
    const user = userEvent.setup();
    const { container } = render(<AgencyNeighborhoodExclusions messages={l} />);

    expect(screen.queryByRole("button", { name: /Include|Exclude/ })).toBeNull();

    await selectCity(user);
    const districtInput = await screen.findByPlaceholderText("نام محله را جستجو کنید...");
    await user.type(districtInput, "هاش");
    await user.click(await screen.findByRole("option", { name: /هاشمیه/ }));

    await waitFor(() => expect(committedNames(container)).toEqual(["هاشمیه"]));
  });

  it("bulk-selects and bulk-removes", async () => {
    mockFetch([
      { city_id: 7, city_name: "مشهد", district: "هاشمیه" },
      { city_id: 7, city_name: "مشهد", district: "هنرستان" },
    ]);
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const user = userEvent.setup();
    const { container } = render(<AgencyNeighborhoodExclusions messages={l} />);
    await waitFor(() => expect(committedNames(container).length).toBe(2));

    await user.click(screen.getByLabelText("select هاشمیه"));
    await user.click(screen.getByLabelText("select هنرستان"));

    const removeButton = screen.getByRole("button", {
      name: new RegExp(`^${l.remove}\\s*\\(2\\)$`),
    });
    await user.click(removeButton);

    await waitFor(() => expect(committedNames(container)).toEqual([]));
  });

  it("PUTs the current items on save", async () => {
    mockFetch([{ city_id: 7, city_name: "مشهد", district: "هاشمیه" }]);
    const user = userEvent.setup();
    const { container } = render(<AgencyNeighborhoodExclusions messages={l} />);
    await waitFor(() => expect(committedNames(container)).toEqual(["هاشمیه"]));

    await user.click(screen.getByRole("button", { name: l.save }));
    await waitFor(() => expect(screen.getByText(l.saved)).toBeTruthy());

    const putCall = fetchMock.mock.calls.find(([, init]) => init?.method === "PUT");
    const body = JSON.parse(putCall![1].body as string);
    expect(body.items).toEqual([{ city_id: 7, district: "هاشمیه" }]);
  });
});