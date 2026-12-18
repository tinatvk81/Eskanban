// @vitest-environment jsdom

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import ListingsPage from "./page";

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
  useRouter: () => ({ refresh: vi.fn(), replace: vi.fn(), push: vi.fn() }),
}));

vi.mock("@/lib/session", () => ({
  getCurrentUser: mocks.getCurrentUser,
  getSessionToken: mocks.getSessionToken,
}));

vi.mock("@/lib/api", () => ({
  apiFetch: mocks.apiFetch,
}));

vi.mock("@/components/Topbar", () => ({
  Topbar: () => <div data-testid="topbar" />,
}));

vi.mock("@/components/AddListingLinkForm", () => ({
  AddListingLinkForm: () => <div data-testid="add-listing-form" />,
}));

vi.mock("@/components/ListingsTable", () => ({
  ListingsTable: () => <div data-testid="listings-table" />,
}));

vi.mock("@/components/IngestionStatusPanel", () => ({
  IngestionStatusPanel: ({
    data,
    error,
  }: {
    data: { sources: unknown[] } | null;
    error: string | null;
  }) => (
    <section
      data-testid="ingestion-panel"
      data-error={error ?? ""}
    >
      {error ?? `sources:${data?.sources.length ?? 0}`}
    </section>
  ),
}));

vi.mock("@/styles/ingestion.css", () => ({}));

const listingResult = {
  ok: true,
  status: 200,
  data: {
    items: [],
    total: 0,
  },
};

const vocabResult = {
  ok: true,
  status: 200,
  data: {},
};

const FILTER_ADVISOR_ID = "223e4567-e89b-42d3-a456-426614174000";
const usersResult = {
  ok: true,
  status: 200,
  data: [{ id: FILTER_ADVISOR_ID, full_name: "Advisor A", role: "advisor", is_active: true }],
};

const ingestionResult = {
  ok: true,
  status: 200,
  data: {
    sources: [
      {
        key: "sheypoor",
        label_fa: "شیپور",
        label_en: "Sheypoor",
        source_status: "planned",
        last_run: null,
      },
      {
        key: "divar",
        label_fa: "دیوار",
        label_en: "Divar",
        source_status: "planned",
        last_run: null,
      },
      {
        key: "ihome",
        label_fa: "آی‌هوم",
        label_en: "iHome",
        source_status: "planned",
        last_run: null,
      },
      {
        key: "kilid",
        label_fa: "کیلید",
        label_en: "Kilid",
        source_status: "planned",
        last_run: null,
      },
    ],
  },
};

function signedIn(
  role: "manager" | "advisor" = "manager",
  mustChangePassword = false,
) {
  mocks.getCurrentUser.mockResolvedValue({
    status: "ok",
    data: {
      user: {
        full_name: "Test User",
        role,
        must_change_password: mustChangePassword,
      },
      agency: {
        name: "Test Agency",
      },
    },
  });
}

function renderPage(
  locale = "fa",
  query: { status?: string; assigned_user_id?: string; source?: string; q?: string } = {},
) {
  return ListingsPage({
    params: Promise.resolve({ locale }),
    searchParams: Promise.resolve(query),
  });
}

beforeEach(() => {
  vi.clearAllMocks();

  signedIn();
  mocks.getSessionToken.mockResolvedValue("test-token");

  mocks.apiFetch.mockImplementation(async (path: string) => {
    if (path === "/api/v1/users") return usersResult;
    if (path.startsWith("/api/v1/listings")) return listingResult;

    if (path === "/api/v1/vocab") {
      return vocabResult;
    }

    if (path === "/api/v1/ingestion/status") {
      return ingestionResult;
    }

    throw new Error(`Unexpected API request: ${path}`);
  });
});

afterEach(() => cleanup());

describe("ListingsPage", () => {
  it("renders the ingestion panel for a Manager and requests its status", async () => {
    const page = await renderPage();
    render(page);

    expect(screen.getByTestId("topbar")).toBeTruthy();
    expect(screen.getByTestId("ingestion-panel").textContent)
      .toBe("sources:4");
    expect(screen.getByTestId("add-listing-form")).toBeTruthy();
    expect(screen.getByText("فعلاً آگهی جدیدی نیست.")).toBeTruthy();

    expect(mocks.apiFetch).toHaveBeenCalledWith(
      "/api/v1/ingestion/status",
      { token: "test-token" },
    );
  });

  it("does not render the ingestion panel or request its API for an Advisor", async () => {
    signedIn("advisor");

    const page = await renderPage();
    render(page);

    expect(screen.queryByTestId("ingestion-panel")).toBeNull();

    expect(mocks.apiFetch).not.toHaveBeenCalledWith(
      "/api/v1/ingestion/status",
      expect.anything(),
    );

    expect(mocks.apiFetch).toHaveBeenCalledWith(
      "/api/v1/listings?status=new&page=1&page_size=20",
      { token: "test-token" },
    );

    expect(screen.getByTestId("add-listing-form")).toBeTruthy();
  });


  it("applies Manager status and responsible-user filters to the API request", async () => {
    await renderPage("fa", { status: "dismissed", assigned_user_id: FILTER_ADVISOR_ID });
    expect(mocks.apiFetch).toHaveBeenCalledWith(
      `/api/v1/listings?status=dismissed&page=1&page_size=20&assigned_user_id=${FILTER_ADVISOR_ID}`,
      { token: "test-token" },
    );
    expect(mocks.apiFetch).toHaveBeenCalledWith("/api/v1/users", { token: "test-token" });
  });

  it("passes source and search filters to the API request", async () => {
    await renderPage("fa", { source: "divar", q: "ویلا" });
    expect(mocks.apiFetch).toHaveBeenCalledWith(
      `/api/v1/listings?status=new&page=1&page_size=20&source=divar&q=${encodeURIComponent("ویلا")}`,
      { token: "test-token" },
    );
  });

  it("omits the status filter when the UI-only all-statuses option is chosen", async () => {
    await renderPage("fa", { status: "all", source: "sheypoor" });
    expect(mocks.apiFetch).toHaveBeenCalledWith(
      "/api/v1/listings?page=1&page_size=20&source=sheypoor",
      { token: "test-token" },
    );
  });

  it("ignores unknown source values", async () => {
    await renderPage("fa", { source: "not-a-source" });
    expect(mocks.apiFetch).toHaveBeenCalledWith(
      "/api/v1/listings?status=new&page=1&page_size=20",
      { token: "test-token" },
    );
  });

  it("does not request the agency user list for an Advisor", async () => {
    signedIn("advisor");
    await renderPage("fa", { status: "dismissed", assigned_user_id: FILTER_ADVISOR_ID });
    expect(mocks.apiFetch).not.toHaveBeenCalledWith("/api/v1/users", { token: "test-token" });
    expect(mocks.apiFetch).toHaveBeenCalledWith(
      "/api/v1/listings?status=dismissed&page=1&page_size=20",
      { token: "test-token" },
    );
  });

  it("keeps the Listings page available when ingestion returns 503", async () => {
    mocks.apiFetch.mockImplementation(async (path: string) => {
      if (path === "/api/v1/users") return usersResult;
      if (path.startsWith("/api/v1/listings")) return listingResult;
      if (path === "/api/v1/vocab") return vocabResult;

      if (path === "/api/v1/ingestion/status") {
        return {
          ok: false,
          status: 503,
          error: { code: "unavailable", message: "Internal details" },
          retryAfter: null,
        };
      }

      throw new Error(`Unexpected API request: ${path}`);
    });

    const page = await renderPage();
    render(page);

    const panel = screen.getByTestId("ingestion-panel");

    expect(panel.textContent).toBe("اطلاعات وضعیت دریافت آگهی‌ها در دسترس نیست.");
    expect(panel.getAttribute("data-error"))
      .toBe("اطلاعات وضعیت دریافت آگهی‌ها در دسترس نیست.");

    expect(screen.getByTestId("add-listing-form")).toBeTruthy();
    expect(screen.queryByTestId("listings-table")).toBeNull();
  });

  it("redirects to login when ingestion returns 401", async () => {
    mocks.apiFetch.mockImplementation(async (path: string) => {
      if (path === "/api/v1/users") return usersResult;
      if (path.startsWith("/api/v1/listings")) return listingResult;
      if (path === "/api/v1/vocab") return vocabResult;

      if (path === "/api/v1/ingestion/status") {
        return {
          ok: false,
          status: 401,
          error: { code: "unauthorized", message: "Unauthorized" },
          retryAfter: null,
        };
      }

      throw new Error(`Unexpected API request: ${path}`);
    });

    await expect(renderPage()).rejects.toThrow("REDIRECT:/fa/login");
  });

  it("redirects unauthenticated users without making API requests", async () => {
    mocks.getCurrentUser.mockResolvedValue({
      status: "unauthenticated",
    });

    await expect(renderPage()).rejects.toThrow("REDIRECT:/fa/login");

    expect(mocks.apiFetch).not.toHaveBeenCalled();
  });

  it("redirects users who must change their password", async () => {
    signedIn("advisor", true);

    await expect(renderPage()).rejects.toThrow(
      "REDIRECT:/fa/change-password",
    );

    expect(mocks.apiFetch).not.toHaveBeenCalled();
  });

  it("shows an unavailable state when the current-user request fails", async () => {
    mocks.getCurrentUser.mockResolvedValue({
      status: "unavailable",
    });

    const page = await renderPage();
    render(page);

    expect(screen.getByRole("alert").textContent)
      .toBe("ارتباط با سرور برقرار نشد. کمی بعد دوباره تلاش کنید.");

    expect(mocks.apiFetch).not.toHaveBeenCalled();
  });
});
