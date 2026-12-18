// @vitest-environment jsdom

import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Topbar } from "./Topbar";
import type { Messages } from "@/i18n/messages/types";
import type { ComponentPropsWithoutRef } from "react";

vi.mock("next/link", () => ({
  default: ({
    href,
    children,
    className,
    hrefLang,
    "aria-current": ariaCurrent,
    "data-parent-active": parentActive,
  }: {
    href: string;
    children?: ComponentPropsWithoutRef<"a">["children"];
    className?: string;
    hrefLang?: string;
    "aria-current"?: ComponentPropsWithoutRef<"a">["aria-current"];
    "data-parent-active"?: string;
  }) => (
    <a
      href={href}
      className={className}
      hrefLang={hrefLang}
      aria-current={ariaCurrent}
      data-parent-active={parentActive}
    >
      {children}
    </a>
  ),
}));

vi.mock("@/components/ThemeToggle", () => ({
  ThemeToggle: () => <button type="button">Theme</button>,
}));

const messages = {
  brand: "Eskanban",
  navigation: {
    main: "Main navigation",
    dashboard: "Dashboard",
    files: "Property files",
    listings: "Listings",
    members: "Agency members",
    neighborhoods: "Neighborhood preferences",
    overviewSection: "Overview",
    propertySection: "Property management",
    listingsSection: "Listing management",
    settingsSection: "Settings",
    agencySettings: "Agency settings",
    accountSettings: "Account settings",
    regionalSettings: "Language & regional settings",
  },
  listings: {
    collected: {
      sources: {
        divar: "Divar",
        sheypoor: "Sheypoor",
        ihome: "iHome",
        kilid: "Kilid",
      },
    },
  },
  theme: { toggle: "Theme", light: "Light", dark: "Dark" },
  language: { switchTo: "Switch language" },
} as unknown as Messages;

afterEach(cleanup);

describe("Topbar navigation", () => {
  it("keeps one Listings destination for the unified workspace", () => {
    render(<Topbar locale="en" t={messages} path="/listings" />);

    expect(screen.getByRole("heading", { name: "Listing management" })).toBeTruthy();
    expect(screen.queryByRole("link", { name: "Collected listings" })).toBeNull();

    const listings = screen.getByRole("link", { name: "Listings" });
    expect(listings.getAttribute("href")).toBe("/en/listings");
    expect(listings.getAttribute("aria-current")).toBe("page");
  });



  it("still shows agency and regional settings as disabled placeholders", () => {
    render(<Topbar locale="en" t={messages} path="/dashboard" />);

    expect(screen.getByText("Agency settings").getAttribute("aria-disabled")).toBe("true");
    expect(screen.getByText("Language & regional settings").getAttribute("aria-disabled")).toBe(
      "true",
    );
  });
});
