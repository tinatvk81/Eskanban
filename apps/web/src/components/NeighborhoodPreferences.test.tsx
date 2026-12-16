// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as faModule from "@/i18n/messages/fa";
import type { Messages } from "@/i18n/messages/types";
import { NeighborhoodPreferences } from "./NeighborhoodPreferences";

vi.mock("@/lib/collectedDistricts", () => ({
  fetchAllCollectedDistricts: vi.fn(),
}));
import { fetchAllCollectedDistricts } from "@/lib/collectedDistricts";

const mod = faModule as unknown as Record<string, unknown>;
const t = (mod.default ?? mod.fa) as Messages;
if (!t) throw new Error("cannot find the fa messages export in @/i18n/messages/fa");
const l = t.neighborhoodPreferences;

const CITY = { id: 7, name: "مشهد", province_id: 1, province_name: "خراسان رضوی", code: "514" };
const fetchMock = vi.fn();

function mockFetch(initialItems: unknown[] = []) {
  fetchMock.mockImplementation(async (url: string, init?: RequestInit) => {
    const u = String(url);

    if (u.startsWith("/api/listings/neighborhood-preferences")) {
      if (init?.method === "PUT") {
        const body = JSON.parse(init.body as string) as { items: Array<Record<string, unknown>> };
        return {
          ok: true,
          json: async () => ({
            items: body.items.map((item) => ({ ...item, city_name: CITY.name })),
          }),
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

describe("NeighborhoodPreferences load", () => {
  it("loads existing preferences on mount and shows the count", async () => {
    mockFetch([{ city_id: 7, city_name: "مشهد", district: "هاشمیه", mode: "include" }]);
    const { container } = render(<NeighborhoodPreferences messages={l} />);

    await waitFor(() => expect(committedNames(container)).toEqual(["هاشمیه"]));
    expect(container.querySelector(".neighborhood-count")?.textContent).toBe("1");
  });
});

describe("NeighborhoodPreferences adding districts", () => {
  it("adds a district the moment it's picked, with no separate Add click", async () => {
    mockFetch([]);
    const user = userEvent.setup();
    const { container } = render(<NeighborhoodPreferences messages={l} />);

    await selectCity(user);

    const districtInput = await screen.findByPlaceholderText("نام محله را جستجو کنید...");
    await user.type(districtInput, "هاش");
    await user.click(await screen.findByRole("option", { name: /هاشمیه/ }));

    await waitFor(() => expect(committedNames(container)).toEqual(["هاشمیه"]));
    expect(container.querySelector(".neighborhood-count")?.textContent).toBe("1");
  });

  it("adds several districts back-to-back without reopening the dropdown", async () => {
    mockFetch([]);
    const user = userEvent.setup();
    const { container } = render(<NeighborhoodPreferences messages={l} />);

    await selectCity(user);
    const districtInput = await screen.findByPlaceholderText("نام محله را جستجو کنید...");

    await user.type(districtInput, "هاش");
    await user.click(await screen.findByRole("option", { name: /هاشمیه/ }));
    await user.type(districtInput, "هنر");
    await user.click(await screen.findByRole("option", { name: /هنرستان/ }));

    await waitFor(() => expect(committedNames(container).sort()).toEqual(["هاشمیه", "هنرستان"].sort()));
    expect(container.querySelector(".neighborhood-count")?.textContent).toBe("2");
  });

  it("disables a district already added for the same city", async () => {
    mockFetch([{ city_id: 7, city_name: "مشهد", district: "هاشمیه", mode: "include" }]);
    const user = userEvent.setup();
    const { container } = render(<NeighborhoodPreferences messages={l} />);
    await waitFor(() => expect(committedNames(container)).toEqual(["هاشمیه"]));

    await selectCity(user);
    const districtInput = await screen.findByPlaceholderText("نام محله را جستجو کنید...");
    await user.type(districtInput, "هاش");

    const option = (await screen.findByRole("option", { name: /هاشمیه/ })) as HTMLButtonElement;
    expect(option.disabled).toBe(true);
  });
});

describe("NeighborhoodPreferences bulk actions", () => {
  it("selects all, bulk-switches mode to exclude, then bulk-removes", async () => {
    mockFetch([
      { city_id: 7, city_name: "مشهد", district: "هاشمیه", mode: "include" },
      { city_id: 7, city_name: "مشهد", district: "هنرستان", mode: "include" },
    ]);
    vi.spyOn(window, "confirm").mockReturnValue(true);

    const user = userEvent.setup();
    const { container } = render(<NeighborhoodPreferences messages={l} />);
    await waitFor(() => expect(committedNames(container).length).toBe(2));

    await user.click(screen.getByLabelText("select هاشمیه"));
    await user.click(screen.getByLabelText("select هنرستان"));

    await user.click(screen.getByRole("button", { name: "تنظیم به Exclude" }));
    expect(screen.getAllByText(l.exclude).length).toBeGreaterThanOrEqual(2);

    const removeButton = screen.getByRole("button", {
      name: new RegExp(`^${l.remove}\\s*\\(2\\)$`),
    });
    await user.click(removeButton);

    await waitFor(() => expect(committedNames(container)).toEqual([]));
  });
});

describe("NeighborhoodPreferences save", () => {
  it("PUTs the current items and shows the saved confirmation", async () => {
    mockFetch([{ city_id: 7, city_name: "مشهد", district: "هاشمیه", mode: "include" }]);
    const user = userEvent.setup();
    const { container } = render(<NeighborhoodPreferences messages={l} />);
    await waitFor(() => expect(committedNames(container)).toEqual(["هاشمیه"]));

    await user.click(screen.getByRole("button", { name: l.save }));

    await waitFor(() => expect(screen.getByText(l.saved)).toBeTruthy());
    const putCall = fetchMock.mock.calls.find(([, init]) => init?.method === "PUT");
    expect(putCall).toBeTruthy();
    const body = JSON.parse(putCall![1].body as string);
    expect(body.items).toEqual([{ city_id: 7, district: "هاشمیه", mode: "include" }]);
  });
});