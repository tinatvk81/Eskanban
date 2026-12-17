// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as faModule from "@/i18n/messages/fa";
import type { Messages } from "@/i18n/messages/types";
import { ChangePasswordForm } from "./ChangePasswordForm";

const { refresh, replace } = vi.hoisted(() => ({ refresh: vi.fn(), replace: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh, replace }) }));

const mod = faModule as unknown as Record<string, unknown>;
const t = (mod.default ?? mod.fa) as Messages;
if (!t) throw new Error("cannot find the fa messages export in @/i18n/messages/fa");

const fetchMock = vi.fn();

async function fillAndSubmit(current = "Old-pass-123", next = "New-pass-456", repeat = next) {
  if (current) await userEvent.type(screen.getByLabelText(t.auth.currentPassword), current);
  if (next) await userEvent.type(screen.getByLabelText(t.auth.newPassword), next);
  if (repeat) await userEvent.type(screen.getByLabelText(t.auth.repeatPassword), repeat);
  await userEvent.click(screen.getByRole("button", { name: t.auth.save }));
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

describe("ChangePasswordForm", () => {
  it("requires all three fields", async () => {
    render(<ChangePasswordForm locale="fa" t={t} />);
    await userEvent.click(screen.getByRole("button", { name: t.auth.save }));
    expect((await screen.findByRole("alert")).textContent).toBe(t.errors.required);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("rejects a mismatched repeat password", async () => {
    render(<ChangePasswordForm locale="fa" t={t} />);
    await fillAndSubmit("Old-pass-123", "New-pass-456", "New-pass-999");
    expect((await screen.findByRole("alert")).textContent).toBe(t.errors.mismatch);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("redirects to the dashboard on success by default", async () => {
    fetchMock.mockResolvedValue({ ok: true, status: 204, json: async () => ({}) });
    render(<ChangePasswordForm locale="fa" t={t} />);
    await fillAndSubmit();
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/fa/dashboard"));
    expect(refresh).toHaveBeenCalledTimes(1);
  });

  it("redirects to login on a 401", async () => {
    fetchMock.mockResolvedValue({ ok: false, status: 401, json: async () => ({}) });
    render(<ChangePasswordForm locale="fa" t={t} />);
    await fillAndSubmit();
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/fa/login"));
  });

  it("shows a backend error", async () => {
    fetchMock.mockResolvedValue({
      ok: false,
      status: 400,
      json: async () => ({ error: { code: "wrong_password" } }),
    });
    render(<ChangePasswordForm locale="fa" t={t} />);
    await fillAndSubmit();
    expect((await screen.findByRole("alert")).textContent).toBe(t.errors.wrongPassword);
    expect(replace).not.toHaveBeenCalled();
  });

  it("in bare mode, stays on the page and shows an inline success message", async () => {
    fetchMock.mockResolvedValue({ ok: true, status: 204, json: async () => ({}) });
    render(<ChangePasswordForm locale="fa" t={t} bare />);
    await fillAndSubmit();
    expect((await screen.findByRole("status")).textContent).toBe(t.account.passwordSaved);
    expect(replace).not.toHaveBeenCalled();
    expect((screen.getByLabelText(t.auth.currentPassword) as HTMLInputElement).value).toBe("");
  });

  it("hides the standalone title and intro in bare mode", () => {
    render(<ChangePasswordForm locale="fa" t={t} bare />);
    expect(screen.queryByText(t.auth.changeTitle)).toBeNull();
  });
});
