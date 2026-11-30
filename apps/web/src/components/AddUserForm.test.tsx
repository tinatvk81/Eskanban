// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as faModule from "@/i18n/messages/fa";
import type { Messages } from "@/i18n/messages/types";
import { AddUserForm } from "./AddUserForm";

const { refresh, replace } = vi.hoisted(() => ({ refresh: vi.fn(), replace: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh, replace }) }));

const mod = faModule as unknown as Record<string, unknown>;
const t = (mod.default ?? mod.fa) as Messages;
if (!t) throw new Error("cannot find the fa messages export in @/i18n/messages/fa");
const u = t.users;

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

describe("AddUserForm", () => {
  it("submits a generated temp password and leaves the optional email out", async () => {
    fetchMock.mockResolvedValue({ ok: true, status: 201, json: async () => ({ id: "u1" }) });
    render(<AddUserForm locale="fa" t={t} />);
    await userEvent.type(screen.getByLabelText(u.nameLabel), "علی رضایی");
    await userEvent.type(screen.getByLabelText(u.phoneLabel), "09121112233");
    await userEvent.click(screen.getByRole("button", { name: u.addButton }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/api/users");
    const body = JSON.parse((init as { body: string }).body) as Record<string, unknown>;
    expect(body.full_name).toBe("علی رضایی");
    expect(body.phone).toBe("09121112233");
    expect(body.role).toBe("advisor");
    expect(body.email).toBeUndefined();
    expect(body.password).toHaveLength(12);
  });

  it("forwards the chosen role and email", async () => {
    fetchMock.mockResolvedValue({ ok: true, status: 201, json: async () => ({ id: "u1" }) });
    render(<AddUserForm locale="fa" t={t} />);
    await userEvent.type(screen.getByLabelText(u.nameLabel), "مریم");
    await userEvent.type(screen.getByLabelText(u.phoneLabel), "09351110000");
    await userEvent.type(screen.getByLabelText(u.emailLabel), "maryam@example.com");
    await userEvent.selectOptions(screen.getByLabelText(u.roleLabel) as HTMLSelectElement, "manager");
    await userEvent.click(screen.getByRole("button", { name: u.addButton }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    const body = JSON.parse((fetchMock.mock.calls[0][1] as { body: string }).body) as Record<string, unknown>;
    expect(body.role).toBe("manager");
    expect(body.email).toBe("maryam@example.com");
  });

  it("shows the temp password notice and resets the fields after success", async () => {
    fetchMock.mockResolvedValue({ ok: true, status: 201, json: async () => ({ id: "u1" }) });
    render(<AddUserForm locale="fa" t={t} />);
    await userEvent.type(screen.getByLabelText(u.nameLabel), "علی رضایی");
    await userEvent.type(screen.getByLabelText(u.phoneLabel), "09121112233");
    await userEvent.click(screen.getByRole("button", { name: u.addButton }));
    await waitFor(() => expect(screen.getByTestId("temp-password-value")).toBeTruthy());
    const body = JSON.parse((fetchMock.mock.calls[0][1] as { body: string }).body) as { password: string };
    expect(screen.getByTestId("temp-password-value").textContent).toBe(body.password);
    expect(screen.getByText(u.created)).toBeTruthy();
    expect((screen.getByLabelText(u.nameLabel) as HTMLInputElement).value).toBe("");
    expect(refresh).toHaveBeenCalledTimes(1);
  });

  it("redirects to login when the session has expired (401)", async () => {
    fetchMock.mockResolvedValue({ ok: false, status: 401, json: async () => ({}) });
    render(<AddUserForm locale="fa" t={t} />);
    await userEvent.type(screen.getByLabelText(u.nameLabel), "علی");
    await userEvent.type(screen.getByLabelText(u.phoneLabel), "09121112233");
    await userEvent.click(screen.getByRole("button", { name: u.addButton }));
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/fa/login"));
    expect(refresh).not.toHaveBeenCalled();
  });

  it("shows an alert for backend rejections", async () => {
    fetchMock.mockResolvedValue({
      ok: false,
      status: 409,
      json: async () => ({ error: { code: "seat_limit_reached" } }),
    });
    render(<AddUserForm locale="fa" t={t} />);
    await userEvent.type(screen.getByLabelText(u.nameLabel), "علی");
    await userEvent.type(screen.getByLabelText(u.phoneLabel), "09121112233");
    await userEvent.click(screen.getByRole("button", { name: u.addButton }));
    await waitFor(() => expect(screen.getByRole("alert")).toBeTruthy());
    expect(refresh).not.toHaveBeenCalled();
  });

  it("shows an alert for network failures", async () => {
    fetchMock.mockRejectedValue(new Error("offline"));
    render(<AddUserForm locale="fa" t={t} />);
    await userEvent.type(screen.getByLabelText(u.nameLabel), "علی");
    await userEvent.type(screen.getByLabelText(u.phoneLabel), "09121112233");
    await userEvent.click(screen.getByRole("button", { name: u.addButton }));
    await waitFor(() => expect(screen.getByRole("alert")).toBeTruthy());
  });
});
