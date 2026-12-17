// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import * as faModule from "@/i18n/messages/fa";
import type { Messages } from "@/i18n/messages/types";
import AccountPage from "./page";

const mocks = vi.hoisted(() => ({
  getCurrentUser: vi.fn(),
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
}));

vi.mock("@/components/Topbar", () => ({
  Topbar: () => <div data-testid="topbar" />,
}));

vi.mock("@/components/AccountProfileForm", () => ({
  AccountProfileForm: ({ user }: { user: { full_name: string } }) => (
    <div data-testid="profile-form">{user.full_name}</div>
  ),
}));

vi.mock("@/components/ChangePasswordForm", () => ({
  ChangePasswordForm: ({ bare }: { bare?: boolean }) => (
    <div data-testid="password-form">{bare ? "bare" : "full"}</div>
  ),
}));

vi.mock("@/styles/files.css", () => ({}));
vi.mock("@/styles/account.css", () => ({}));

const mod = faModule as unknown as Record<string, unknown>;
const t = (mod.default ?? mod.fa) as Messages;
if (!t) throw new Error("cannot find the fa messages export in @/i18n/messages/fa");
const a = t.account;

function signedIn(mustChangePassword = false) {
  mocks.getCurrentUser.mockResolvedValue({
    status: "ok",
    data: {
      user: {
        id: "11111111-1111-4111-8111-111111111111",
        full_name: "علی رضایی",
        phone: "09121112233",
        email: "ali@example.com",
        role: "advisor",
        is_active: true,
        must_change_password: mustChangePassword,
      },
      agency: { name: "آژانس تست", seat_limit: 5 },
    },
  });
}

function renderPage(locale = "fa") {
  return AccountPage({ params: Promise.resolve({ locale }) });
}

beforeEach(() => {
  vi.clearAllMocks();
  signedIn();
});

afterEach(() => cleanup());

describe("AccountPage", () => {
  it("renders the profile form (prefilled) and the password form in bare mode", async () => {
    const page = await renderPage();
    render(page);

    expect(screen.getByTestId("topbar")).toBeTruthy();
    expect(screen.getByText(a.title)).toBeTruthy();
    expect(screen.getByTestId("profile-form").textContent).toBe("علی رضایی");
    expect(screen.getByTestId("password-form").textContent).toBe("bare");
  });

  it("shows an unavailable alert when the current-user request fails", async () => {
    mocks.getCurrentUser.mockResolvedValue({ status: "unavailable" });

    const page = await renderPage();
    render(page);

    expect(screen.getByRole("alert").textContent).toBe(t.errors.unavailable);
    expect(screen.queryByTestId("profile-form")).toBeNull();
  });

  it("returns 404 for an unknown locale", async () => {
    await expect(renderPage("de")).rejects.toThrow("NOT_FOUND");
    expect(mocks.getCurrentUser).not.toHaveBeenCalled();
  });

  it("redirects unauthenticated users", async () => {
    mocks.getCurrentUser.mockResolvedValue({ status: "unauthenticated" });

    await expect(renderPage()).rejects.toThrow("REDIRECT:/fa/login");
  });

  it("redirects users who must change their password", async () => {
    signedIn(true);

    await expect(renderPage()).rejects.toThrow("REDIRECT:/fa/change-password");
  });

  it("is reachable for every role, not just managers", async () => {
    signedIn(); // role is "advisor" in the fixture above
    const page = await renderPage();
    expect(() => render(page)).not.toThrow();
  });
});
