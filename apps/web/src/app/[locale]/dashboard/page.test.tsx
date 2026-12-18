// @vitest-environment jsdom

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import DashboardPage from "./page";
import type { PropertyRow } from "@/lib/propertyTypes";

const mocks = vi.hoisted(() => ({
  getCurrentUser: vi.fn(),
  getSessionToken: vi.fn(),
  apiFetch: vi.fn(),
  redirect: vi.fn((path: string): never => {
    throw new Error(`REDIRECT:${path}`);
  }),
  notFound: vi.fn((): never => {
    throw new Error("NOT_FOUND");
  }),
}));

vi.mock("next/navigation", () => ({
  redirect: mocks.redirect,
  notFound: mocks.notFound,
}));

vi.mock("next/link", () => ({
  default: ({ href, children }: { href: string; children?: ReactNode }) => (
    <a href={href}>{children}</a>
  ),
}));

vi.mock("@/lib/session", () => ({
  getCurrentUser: mocks.getCurrentUser,
  getSessionToken: mocks.getSessionToken,
}));

vi.mock("@/lib/api", () => ({ apiFetch: mocks.apiFetch }));

vi.mock("@/i18n/getMessages", () => ({
  getMessages: (locale: string) => ({
    errors: {
      unavailable: "Service unavailable",
      generic: "Something went wrong",
      forbidden: "Forbidden",
      versionConflict: "Version conflict",
      notFound: "Not found",
      userNotFound: "User not found",
      invalidCredentials: "Invalid credentials",
      accountLocked: "Account locked",
      weakPassword: "Weak password",
      wrongPassword: "Wrong password",
    },
    dashboard: {
      welcome: locale === "fa" ? "خوش آمدید" : "Welcome",
      pageTitle: locale === "fa" ? "داشبورد مدیریت" : "Management dashboard",
      pageSubtitle: "Subtitle",
      bannerDateLabel: "Today",
      bannerMessage: "Message",
      cards: {
        totalFiles: "Total files",
        totalFilesHint: "Overall",
        active: "Active",
        activeHint: "{percent}% of all",
        inactive: "Inactive",
        inactiveHint: "Follow up",
        newThisWeek: "Added this week",
        newThisWeekHint: "Last 7 days",
      },
      recentTitle: "Recent activity",
      recentSubtitle: "Latest files",
      recentEmpty: "Nothing yet",
      viewFiles: "View files",
      listTitle: "Listings",
      listSubtitle: "Newest first",
      allAdvisors: "همهٔ مشاوران",
      advisorFilterLabel: "Filter",
      columns: {
        title: "Title",
        neighborhood: "Neighborhood",
        area: "Area",
        status: "Status",
        advisor: "Advisor",
      },
      dealSeparator: " / ",
      areaUnit: " m²",
      showing: "Showing {from} to {to} of {total}",
      tableEmpty: "No listings",
      relative: {
        today: "Today",
        yesterday: "Yesterday",
        daysAgo: "۴ days ago",
        weeksAgo: "{n} weeks ago",
      },
    },
    auth: { logout: "Logout" },
    files: {
      statusOptions: { active: "فعال", inactive: "غیرفعال", closed: "قطعی‌شده", any: "همه" },
      pagination: "Pagination",
      pageOf: "Page {page} of {pages}",
      prev: "Prev",
      next: "Next",
    },
    theme: { toggle: "Theme", light: "Light", dark: "Dark" },
    language: { switchTo: "Switch language" },
  }),
}));

vi.mock("@/components/Topbar", () => ({
  Topbar: ({ children }: { children?: ReactNode }) => (
    <>
      <div data-testid="topbar" />
      {children}
    </>
  ),
}));

vi.mock("@/components/LogoutButton", () => ({
  LogoutButton: () => <div data-testid="logout-button" />,
}));

const advisorId = "11111111-1111-4111-8111-111111111111";

const stats = {
  total_active: 40,
  total_files: 48,
  total_inactive: 8,
  new_this_week: 6,
  by_deal_type: { sale: 10, presale: 3, rent: 20, mortgage: 7 },
  urgent: 2,
  contracts_overdue: 1,
  contracts_ending_7_days: 3,
  contracts_ending_30_days: 6,
};

const vocab = {
  deal_types: [
    { key: "rent", fa: "اجاره", en: "Rent" },
    { key: "sale", fa: "فروش", en: "Sale" },
  ],
  property_types: [{ key: "apartment", fa: "آپارتمان", en: "Apartment" }],
  statuses: [
    { key: "active", fa: "فعال", en: "Active" },
    { key: "inactive", fa: "غیرفعال", en: "Inactive" },
  ],
};

function makeRow(id: string, over: Partial<PropertyRow> = {}): PropertyRow {
  return {
    id,
    version: 1,
    status: "active",
    deal_type: "rent",
    property_types: ["apartment"],
    owner: { id: "owner-1", full_name: "آرش رئیسی" },
    shared_with_agency: false,
    is_favorite: false,
    can_edit: true,
    city: { id: 9, name: "مشهد", province_id: 8, province_name: "خراسان رضوی" },
    district: "وکیل‌آباد",
    main_area_m2: 62,
    rooms: 2,
    floor: 1,
    price_total: null,
    deposit: 500_000_000,
    monthly_rent: 15_000_000,
    contract_end_date: null,
    is_urgent_now: false,
    created_at: new Date(Date.now() - 4.5 * 86_400_000).toISOString(),
    ...over,
  };
}

const listRows = [
  makeRow("row-1"),
  makeRow("row-2", { status: "inactive" }),
  makeRow("row-3", { owner: { id: "owner-2", full_name: "سارا احمدی" } }),
  makeRow("row-4", { deal_type: "sale" }),
  makeRow("row-5", { district: null }),
];

const list = { items: listRows, total: 48, page: 1, page_size: 5, total_pages: 10 };
const recent = {
  items: [makeRow("recent-1"), makeRow("recent-2", { deal_type: "sale" })],
  total: 2,
  page: 1,
  page_size: 4,
  total_pages: 1,
};

const users = [
  { id: advisorId, full_name: "سارا احمدی", is_active: true },
  { id: "22222222-2222-4222-8222-222222222222", full_name: "غیرفعال", is_active: false },
];

function route(url: string, overrides: Record<string, { status: number; code?: string } | undefined>) {
  const ok = (data: unknown) => ({ ok: true, status: 200, data });
  // The advisor-filtered table request and the recent-activity request share the
  // status/sort parameters; they differ in page_size (5 table, 4 recent).
  if (url.startsWith("/api/v1/properties/stats")) {
    const failing = overrides.stats;
    return failing
      ? { ok: false, status: failing.status, error: { code: failing.code ?? "boom", message: "boom" }, retryAfter: null }
      : ok(stats);
  }
  if (url.includes("page_size=5")) {
    const failing = overrides.list;
    return failing
      ? { ok: false, status: failing.status, error: { code: failing.code ?? "boom", message: "boom" }, retryAfter: null }
      : ok(list);
  }
  if (url.includes("page_size=4")) {
    const failing = overrides.recent;
    return failing
      ? { ok: false, status: failing.status, error: { code: failing.code ?? "boom", message: "boom" }, retryAfter: null }
      : ok(recent);
  }
  if (url.startsWith("/api/v1/vocab")) return ok(vocab);
  if (url.startsWith("/api/v1/users")) return ok(users);
  throw new Error(`unexpected apiFetch url: ${url}`);
}

function mockApis(failing?: { key: string; status: number; code?: string }) {
  const overrides: Record<string, { status: number; code?: string } | undefined> = {};
  if (failing) overrides[failing.key] = failing;
  mocks.apiFetch.mockImplementation(async (url: string) => route(url, overrides));
}

function signedIn(role: "manager" | "advisor" = "manager", mustChange = false) {
  mocks.getCurrentUser.mockResolvedValue({
    status: "ok",
    data: {
      user: {
        id: "user-1",
        full_name: "آرش رئیسی",
        role,
        must_change_password: mustChange,
      },
      agency: { name: "Test Agency", plan: "small", seat_limit: 10 },
    },
  });
}

async function renderPage(locale = "fa", searchParams?: Record<string, string>) {
  const ui = await DashboardPage({
    params: Promise.resolve({ locale }),
    searchParams: Promise.resolve(searchParams ?? {}),
  });
  return render(ui);
}

beforeEach(() => {
  vi.clearAllMocks();
  mocks.getSessionToken.mockResolvedValue("test-token");
  mockApis();
});

afterEach(() => cleanup());

describe("dashboard page", () => {
  it("returns 404 for an unknown locale", async () => {
    await expect(renderPage("xx")).rejects.toThrow("NOT_FOUND");
  });

  it("redirects unauthenticated users to login without requesting data", async () => {
    mocks.getCurrentUser.mockResolvedValue({ status: "unauthenticated" });
    await expect(renderPage()).rejects.toThrow("REDIRECT:/fa/login");
    expect(mocks.apiFetch).not.toHaveBeenCalled();
  });

  it("redirects users who must change their password", async () => {
    signedIn("advisor", true);
    await expect(renderPage()).rejects.toThrow("REDIRECT:/fa/change-password");
    expect(mocks.apiFetch).not.toHaveBeenCalled();
  });

  it("shows the unavailable state when the current-user request fails", async () => {
    mocks.getCurrentUser.mockResolvedValue({ status: "unavailable" });
    await renderPage();
    expect(screen.getByRole("alert").textContent).toBe("Service unavailable");
    expect(mocks.apiFetch).not.toHaveBeenCalled();
  });

  it("renders the banner, the four stat cards and the welcome name for a manager", async () => {
    signedIn("manager");
    await renderPage();

    expect(screen.getByText("داشبورد مدیریت")).toBeTruthy();
    expect(screen.getByText("آرش، خوش آمدید!")).toBeTruthy();
    expect(screen.getByText("Total files")).toBeTruthy();
    expect(screen.getByText("Inactive")).toBeTruthy();
    expect(screen.getByText("Added this week")).toBeTruthy();
    // 40 of 48 active files -> 83%.
    expect(screen.getByText("۸۳% of all")).toBeTruthy();
    expect(screen.getByText(new Intl.NumberFormat("fa-IR").format(48))).toBeTruthy();
  });

  it("renders the listings table with title, neighborhood, area, status and advisor", async () => {
    signedIn("manager");
    await renderPage();

    expect(screen.getByText("Listings")).toBeTruthy();
    expect(screen.getAllByRole("link", { name: "آپارتمان وکیل‌آباد" }).length).toBeGreaterThan(0);
    expect(screen.getByText("غیرفعال")).toBeTruthy();
    expect(screen.getAllByText("سارا احمدی").length).toBeGreaterThan(0);
    expect(screen.getByText("Showing ۱ to ۵ of ۴۸")).toBeTruthy();
  });

  it("renders recent activity with a relative time and a link to the files", async () => {
    signedIn("manager");
    await renderPage();

    expect(screen.getByText("Recent activity")).toBeTruthy();
    expect(screen.getAllByText("۴ days ago").length).toBeGreaterThan(0);
    expect(screen.getByRole("link", { name: "View files" })).toBeTruthy();
  });

  it("shows the manager-only advisor filter and requests the user list", async () => {
    signedIn("manager");
    await renderPage();

    expect(mocks.apiFetch).toHaveBeenCalledWith("/api/v1/users", { token: "test-token" });
    expect(screen.getByRole("combobox")).toBeTruthy();
    expect(screen.getByText("همهٔ مشاوران")).toBeTruthy();
  });

  it("passes the selected advisor to the table request", async () => {
    signedIn("manager");
    await renderPage("fa", { advisor: advisorId });

    const tableCall = mocks.apiFetch.mock.calls.find(([url]) =>
      String(url).includes("page_size=5"),
    );
    expect(String(tableCall?.[0])).toContain(`owner_user_id=${advisorId}`);
  });

  it("shows no advisor filter and skips the user list for an advisor", async () => {
    signedIn("advisor");
    await renderPage();

    expect(
      mocks.apiFetch.mock.calls.some(([url]) => String(url).startsWith("/api/v1/users")),
    ).toBe(false);
    expect(screen.queryByRole("combobox")).toBeNull();
  });

  it("builds dashboard pagination links", async () => {
    signedIn("manager");
    await renderPage();

    const nextPage = screen.getByRole("link", { name: "Next" }) as HTMLAnchorElement;
    expect(nextPage.getAttribute("href")).toBe("/fa/dashboard?page=2");
  });

  it("shows the empty message when the table has no rows", async () => {
    signedIn("manager");
    mocks.apiFetch.mockImplementation(async (url: string) => {
      const ok = (data: unknown) => ({ ok: true, status: 200, data });
      if (url.startsWith("/api/v1/properties/stats")) return ok(stats);
      if (url.includes("page_size=5"))
        return ok({ items: [], total: 0, page: 1, page_size: 5, total_pages: 1 });
      if (url.includes("page_size=4")) return ok(recent);
      if (url.startsWith("/api/v1/vocab")) return ok(vocab);
      if (url.startsWith("/api/v1/users")) return ok(users);
      throw new Error(`unexpected apiFetch url: ${url}`);
    });

    await renderPage();
    expect(screen.getByText("No listings")).toBeTruthy();
  });

  it("redirects to login when a data request returns 401", async () => {
    signedIn("manager");
    mocks.apiFetch.mockResolvedValue({
      ok: false,
      status: 401,
      error: { code: "unauthorized", message: "Unauthorized" },
      retryAfter: null,
    });
    await expect(renderPage()).rejects.toThrow("REDIRECT:/fa/login");
  });

  it("shows the unavailable message when the statistics API returns 503", async () => {
    signedIn("manager");
    mockApis({ key: "stats", status: 503, code: "unavailable" });
    await renderPage();

    expect(screen.getByRole("alert").textContent).toBe("Service unavailable");
    expect(screen.queryByText("Total files")).toBeNull();
  });

  it("renders the English dashboard heading for the English locale", async () => {
    signedIn("manager");
    await renderPage("en");
    expect(screen.getByText("Management dashboard")).toBeTruthy();
  });
});
