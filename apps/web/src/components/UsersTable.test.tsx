// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as faModule from "@/i18n/messages/fa";
import type { Messages } from "@/i18n/messages/types";
import type { ApiUser } from "@/lib/types";
import { UsersTable } from "./UsersTable";

const { refresh, replace } = vi.hoisted(() => ({ refresh: vi.fn(), replace: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh, replace }) }));

const mod = faModule as unknown as Record<string, unknown>;
const t = (mod.default ?? mod.fa) as Messages;
if (!t) throw new Error("cannot find the fa messages export in @/i18n/messages/fa");
const u = t.users;

const fetchMock = vi.fn();
let confirmSpy: ReturnType<typeof vi.spyOn>;

function makeUser(over: Partial<ApiUser> = {}): ApiUser {
  return {
    id: "11111111-1111-4111-8111-111111111111",
    full_name: "علی رضایی",
    phone: "09121112233",
    email: "ali@example.com",
    role: "advisor",
    is_active: true,
    ...over,
  } as unknown as ApiUser;
}

beforeEach(() => {
  refresh.mockReset();
  replace.mockReset();
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
  confirmSpy = vi.spyOn(window, "confirm").mockReturnValue(true);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  confirmSpy.mockRestore();
});

describe("UsersTable rendering", () => {
  it("shows name, phone, role and status columns for an active advisor", () => {
    render(<UsersTable locale="fa" t={t} users={[makeUser()]} />);
    expect(screen.getByText("علی رضایی")).toBeTruthy();
    expect(screen.getByText("09121112233")).toBeTruthy();
    expect(screen.getByText(u.roleAdvisor)).toBeTruthy();
    expect(screen.getByText(u.statusActive)).toBeTruthy();
    expect(screen.getByRole("button", { name: u.deactivate })).toBeTruthy();
    expect(screen.getByRole("button", { name: u.resetPassword })).toBeTruthy();
  });

  it("shows the inactive state and an activate button for a deactivated manager", () => {
    render(<UsersTable locale="fa" t={t} users={[makeUser({ role: "manager", is_active: false, email: null })]} />);
    expect(screen.getByText(u.roleManager)).toBeTruthy();
    expect(screen.getAllByText(u.statusInactive).length).toBeGreaterThan(0);
    expect(screen.getByRole("button", { name: u.activate })).toBeTruthy();
  });

  it("shows the empty message when there are no users", () => {
    render(<UsersTable locale="fa" t={t} users={[]} />);
    expect(screen.getByText(u.empty)).toBeTruthy();
  });
});

describe("UsersTable actions", () => {
  it("deactivates after confirmation and refreshes the list", async () => {
    fetchMock.mockResolvedValue({ ok: true, status: 200, json: async () => ({}) });
    render(<UsersTable locale="fa" t={t} users={[makeUser()]} />);
    await userEvent.click(screen.getByRole("button", { name: u.deactivate }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/api/users/11111111-1111-4111-8111-111111111111/deactivate");
    expect((init as { body: string }).body).toBe("{}");
    expect(confirmSpy).toHaveBeenCalledWith(u.confirmDeactivate);
    expect(refresh).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("status").textContent).toBe(u.deactivatedMsg);
  });

  it("does nothing when the deactivate confirm is cancelled", async () => {
    confirmSpy.mockReturnValue(false);
    render(<UsersTable locale="fa" t={t} users={[makeUser()]} />);
    await userEvent.click(screen.getByRole("button", { name: u.deactivate }));
    expect(fetchMock).not.toHaveBeenCalled();
    expect(refresh).not.toHaveBeenCalled();
  });

  it("activates a deactivated user without a confirm dialog", async () => {
    fetchMock.mockResolvedValue({ ok: true, status: 200, json: async () => ({}) });
    render(<UsersTable locale="fa" t={t} users={[makeUser({ is_active: false })]} />);
    await userEvent.click(screen.getByRole("button", { name: u.activate }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    expect(fetchMock.mock.calls[0][0]).toBe("/api/users/11111111-1111-4111-8111-111111111111/activate");
    expect(confirmSpy).not.toHaveBeenCalled();
    expect(refresh).toHaveBeenCalledTimes(1);
  });

  it("resets the password and reveals the temp value", async () => {
    fetchMock.mockResolvedValue({ ok: true, status: 200, json: async () => ({}) });
    render(<UsersTable locale="fa" t={t} users={[makeUser()]} />);
    await userEvent.click(screen.getByRole("button", { name: u.resetPassword }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toContain("/reset-password");
    const body = JSON.parse((init as { body: string }).body) as { new_password: string };
    expect(body.new_password).toHaveLength(12);
    expect(screen.getByTestId("temp-password-value").textContent).toBe(body.new_password);
    expect(refresh).toHaveBeenCalledTimes(1);
  });

  it("surfaces backend rejections as a status notice", async () => {
    fetchMock.mockResolvedValue({
      ok: false,
      status: 409,
      json: async () => ({ error: { code: "seat_limit_reached" } }),
    });
    render(<UsersTable locale="fa" t={t} users={[makeUser({ is_active: false })]} />);
    await userEvent.click(screen.getByRole("button", { name: u.activate }));
    await waitFor(() => expect(screen.getByRole("status")).toBeTruthy());
    expect(refresh).not.toHaveBeenCalled();
  });

  it("surfaces network failures as a status notice", async () => {
    fetchMock.mockRejectedValue(new Error("offline"));
    render(<UsersTable locale="fa" t={t} users={[makeUser()]} />);
    await userEvent.click(screen.getByRole("button", { name: u.resetPassword }));
    await waitFor(() => expect(screen.getByRole("status")).toBeTruthy());
    expect(refresh).not.toHaveBeenCalled();
  });
});
