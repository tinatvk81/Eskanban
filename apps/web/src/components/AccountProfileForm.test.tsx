// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as faModule from "@/i18n/messages/fa";
import type { Messages } from "@/i18n/messages/types";
import type { ApiUser } from "@/lib/types";
import { AccountProfileForm } from "./AccountProfileForm";

const { refresh, replace } = vi.hoisted(() => ({ refresh: vi.fn(), replace: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh, replace }) }));

const mod = faModule as unknown as Record<string, unknown>;
const t = (mod.default ?? mod.fa) as Messages;
if (!t) throw new Error("cannot find the fa messages export in @/i18n/messages/fa");
const a = t.account;

const user: ApiUser = {
  id: "u1",
  full_name: "علی رضایی",
  phone: "09121112233",
  email: "ali@example.com",
  role: "advisor",
  is_active: true,
  must_change_password: false,
  theme_override: null,
  currency_override: null,
};

const fetchMock = vi.fn();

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

describe("AccountProfileForm", () => {
  it("pre-fills the current name, phone and email, with phone read-only", () => {
    render(<AccountProfileForm locale="fa" t={t} user={user} />);
    expect((screen.getByLabelText(a.nameLabel) as HTMLInputElement).value).toBe("علی رضایی");
    expect((screen.getByLabelText(a.emailLabel) as HTMLInputElement).value).toBe("ali@example.com");
    const phoneInput = screen.getByLabelText(a.phoneLabel) as HTMLInputElement;
    expect(phoneInput.value).toBe("09121112233");
    expect(phoneInput.disabled).toBe(true);
  });

  it("submits the edited name and email to the BFF route", async () => {
    fetchMock.mockResolvedValue({ ok: true, status: 200, json: async () => ({}) });
    render(<AccountProfileForm locale="fa" t={t} user={user} />);
    const name = screen.getByLabelText(a.nameLabel);
    await userEvent.clear(name);
    await userEvent.type(name, "نام جدید");
    await userEvent.click(screen.getByRole("button", { name: a.save }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/api/auth/profile");
    expect(init.method).toBe("PUT");
    const body = JSON.parse((init as { body: string }).body) as Record<string, unknown>;
    expect(body.full_name).toBe("نام جدید");
    expect(body.email).toBe("ali@example.com");
  });

  it("shows a success message and refreshes after saving", async () => {
    fetchMock.mockResolvedValue({ ok: true, status: 200, json: async () => ({}) });
    render(<AccountProfileForm locale="fa" t={t} user={user} />);
    await userEvent.click(screen.getByRole("button", { name: a.save }));
    await waitFor(() => expect(screen.getByRole("status").textContent).toBe(a.saved));
    expect(refresh).toHaveBeenCalledTimes(1);
  });

  it("redirects to login when the session has expired (401)", async () => {
    fetchMock.mockResolvedValue({ ok: false, status: 401, json: async () => ({}) });
    render(<AccountProfileForm locale="fa" t={t} user={user} />);
    await userEvent.click(screen.getByRole("button", { name: a.save }));
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/fa/login"));
    expect(refresh).not.toHaveBeenCalled();
  });

  it("shows a backend error, e.g. a duplicate email", async () => {
    fetchMock.mockResolvedValue({
      ok: false,
      status: 409,
      json: async () => ({ error: { code: "email_taken" } }),
    });
    render(<AccountProfileForm locale="fa" t={t} user={user} />);
    await userEvent.click(screen.getByRole("button", { name: a.save }));
    await waitFor(() => expect(screen.getByRole("alert").textContent).toBe(t.errors.emailTaken));
    expect(refresh).not.toHaveBeenCalled();
  });

  it("shows an alert for network failures", async () => {
    fetchMock.mockRejectedValue(new Error("offline"));
    render(<AccountProfileForm locale="fa" t={t} user={user} />);
    await userEvent.click(screen.getByRole("button", { name: a.save }));
    await waitFor(() => expect(screen.getByRole("alert")).toBeTruthy());
  });
});
