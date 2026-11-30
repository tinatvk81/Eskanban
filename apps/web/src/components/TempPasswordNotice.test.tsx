// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as faModule from "@/i18n/messages/fa";
import type { Messages } from "@/i18n/messages/types";
import { TempPasswordNotice } from "./TempPasswordNotice";

const mod = faModule as unknown as Record<string, unknown>;
const t = (mod.default ?? mod.fa) as Messages;
if (!t) throw new Error("cannot find the fa messages export in @/i18n/messages/fa");
const u = t.users;

const writeText = vi.fn();

beforeEach(() => {
  writeText.mockReset();
  Object.defineProperty(navigator, "clipboard", {
    value: { writeText },
    configurable: true,
  });
});

afterEach(() => {
  cleanup();
});

describe("TempPasswordNotice", () => {
  it("shows the temp password with the copy action", () => {
    render(<TempPasswordNotice t={t} password="Abc123Def456" />);
    expect(screen.getByTestId("temp-password-value").textContent).toBe("Abc123Def456");
    expect(screen.getByText(u.tempTitle)).toBeTruthy();
    expect(screen.getByRole("button", { name: u.tempCopy })).toBeTruthy();
  });

  it("copies the password and switches to the copied state", async () => {
    writeText.mockResolvedValue(undefined);
    render(<TempPasswordNotice t={t} password="Abc123Def456" />);
    await userEvent.click(screen.getByRole("button", { name: u.tempCopy }));
    expect(writeText).toHaveBeenCalledWith("Abc123Def456");
    expect(screen.getByRole("button", { name: u.copied })).toBeTruthy();
  });

  it("stays in the copy state when the clipboard fails", async () => {
    writeText.mockRejectedValue(new Error("denied"));
    render(<TempPasswordNotice t={t} password="Abc123Def456" />);
    await userEvent.click(screen.getByRole("button", { name: u.tempCopy }));
    expect(screen.getByRole("button", { name: u.tempCopy })).toBeTruthy();
  });
});
