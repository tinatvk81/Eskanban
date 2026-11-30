// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import * as faModule from "@/i18n/messages/fa";
import type { Messages } from "@/i18n/messages/types";
import UsersPage from "./page";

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

vi.mock("@/components/UsersTable", () => ({
  UsersTable: ({ users }: { users: unknown[] }) => (
    <div data-testid="users-table">count:{users.length}</div>
  ),
}));

vi.mock("@/components/AddUserForm", () => ({
  AddUserForm: () => <div data-testid="add-user-form" />,
}));

vi.mock("@/styles/users.css", () => ({}));

const mod = faModule as unknown as Record<string, unknown>;
const t = (mod.default ?? mod.fa) as Messages;
if (!t) throw new Error("cannot find the fa messages export in @/i18n/messages/fa");
const u = t.users;

function makeUser(over: Record<string, unknown> = {}) {
  return {
    id: "11111111-1111-4111-8111-111111111111",
    full_name: "علی رضایی",
    phone: "09121112233",
    email: "ali@example.com",
    role: "advisor",
    is_active: true,
    must_change_password: false,
    ...over,
  };
}

function signedIn(
  role: "manager" | "advisor" = "manager",
  mustChangePassword = false,
  seatLimit = 5,
) {
  mocks.getCurrentUser.mockResolvedValue({
    status: "ok",
    data: {
      user: {
        full_name: "مدیر تست",
        role,
        is_active: true,
        must_change_password: mustChangePassword,
      },
      agency: { name: "آژانس تست", seat_limit: seatLimit },
    },
  });
}

function renderPage(locale = "fa") {
  return UsersPage({ params: Promise.resolve({ locale }) });
}

const twoUsers = [
  makeUser(),
  makeUser({ id: "22222222-2222-4222-8222-222222222222", is_active: false, email: null }),
];

beforeEach(() => {
  vi.clearAllMocks();
  signedIn();
  mocks.getSessionToken.mockResolvedValue("test-token");
  mocks.apiFetch.mockResolvedValue({ ok: true, status: 200, data: twoUsers, retryAfter: null });
});

afterEach(() => cleanup());

describe("UsersPage", () => {
  it("renders seats summary, add form and users table for a manager", async () => {
    const page = await renderPage();
    render(page);

    expect(screen.getByTestId("topbar")).toBeTruthy();
    expect(screen.getByTestId("add-user-form")).toBeTruthy();
    expect(screen.getByTestId("users-table").textContent).toBe("count:2");
    expect(mocks.apiFetch).toHaveBeenCalledWith("/api/v1/users", { token: "test-token" });

    const fmt = (n: number) => new Intl.NumberFormat("fa-IR").format(n);
    expect(screen.getByTestId("seats-summary").textContent).toBe(
      u.seatsSummary.replace("{active}", fmt(1)).replace("{limit}", fmt(5)),
    );
    expect(screen.getByTestId("seats-remaining").textContent).toBe(
      u.seatsFree.replace("{n}", fmt(4)),
    );
  });

  it("shows the full-seats state when every seat is taken", async () => {
    signedIn("manager", false, 2);
    mocks.apiFetch.mockResolvedValue({
      ok: true,
      status: 200,
      data: [makeUser(), makeUser({ id: "22222222-2222-4222-8222-222222222222" })],
      retryAfter: null,
    });

    const page = await renderPage();
    render(page);

    const remaining = screen.getByTestId("seats-remaining");
    expect(remaining.textContent).toBe(u.seatsFull);
    expect(remaining.className).toContain("users-seats__full");
  });

  it("shows an unavailable alert when the current-user request fails", async () => {
    mocks.getCurrentUser.mockResolvedValue({ status: "unavailable" });

    const page = await renderPage();
    render(page);

    expect(screen.getByRole("alert").textContent).toBe(t.errors.unavailable);
    expect(mocks.apiFetch).not.toHaveBeenCalled();
  });

  it("shows an unavailable alert instead of the table when the list request fails", async () => {
    mocks.apiFetch.mockResolvedValue({
      ok: false,
      status: 503,
      error: { code: "unavailable", message: "Internal details" },
      retryAfter: null,
    });

    const page = await renderPage();
    render(page);

    expect(screen.getByRole("alert").textContent).toBe(t.errors.unavailable);
    expect(screen.queryByTestId("users-table")).toBeNull();
  });

  it("returns 404 for advisors without touching the API", async () => {
    signedIn("advisor");

    await expect(renderPage()).rejects.toThrow("NOT_FOUND");
    expect(mocks.apiFetch).not.toHaveBeenCalled();
  });

  it("returns 404 for an unknown locale", async () => {
    await expect(renderPage("de")).rejects.toThrow("NOT_FOUND");
    expect(mocks.getCurrentUser).not.toHaveBeenCalled();
  });

  it("redirects unauthenticated users without making API requests", async () => {
    mocks.getCurrentUser.mockResolvedValue({ status: "unauthenticated" });

    await expect(renderPage()).rejects.toThrow("REDIRECT:/fa/login");
    expect(mocks.apiFetch).not.toHaveBeenCalled();
  });

  it("redirects users who must change their password", async () => {
    signedIn("manager", true);

    await expect(renderPage()).rejects.toThrow("REDIRECT:/fa/change-password");
    expect(mocks.apiFetch).not.toHaveBeenCalled();
  });

  it("redirects to login when the list request returns 401", async () => {
    mocks.apiFetch.mockResolvedValue({
      ok: false,
      status: 401,
      error: { code: "unauthorized", message: "Unauthorized" },
      retryAfter: null,
    });

    await expect(renderPage()).rejects.toThrow("REDIRECT:/fa/login");
  });
});
