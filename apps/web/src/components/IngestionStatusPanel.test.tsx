// @vitest-environment jsdom

import { describe, expect, it } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach } from "vitest";
import { getMessages } from "@/i18n/getMessages";
import { IngestionStatusPanel } from "./IngestionStatusPanel";
import type { IngestionStatusResponse } from "@/lib/ingestionTypes";

const messages = getMessages("fa").listings.ingestion;

const emptyData: IngestionStatusResponse = {
  sources: [
    { key: "sheypoor", label_fa: "شیپور", label_en: "Sheypoor", source_status: "planned", last_run: null },
    { key: "divar", label_fa: "دیوار", label_en: "Divar", source_status: "planned", last_run: null },
    { key: "ihome", label_fa: "آی‌هوم", label_en: "iHome", source_status: "planned", last_run: null },
    { key: "kilid", label_fa: "کیلید", label_en: "Kilid", source_status: "planned", last_run: null },
  ],
};

afterEach(() => cleanup());

describe("IngestionStatusPanel", () => {
  it("renders all four sources and their no-run state", () => {
    render(
      <IngestionStatusPanel
        locale="fa"
        messages={messages}
        data={emptyData}
      />,
    );

    for (const name of ["شیپور", "دیوار", "آی‌هوم", "کیلید"]) {
      expect(screen.getByText(name)).toBeTruthy();
    }

    expect(screen.getAllByText(messages.noRuns)).toHaveLength(4);
    expect(screen.getAllByText(messages.sourceStatus.planned)).toHaveLength(4);
  });

  it("links each compact card to that source's listings", () => {
    render(
      <IngestionStatusPanel
        locale="fa"
        messages={messages}
        data={emptyData}
      />,
    );

    const link = screen.getByText(
      messages.viewSource.replace("{source}", "شیپور"),
    );
    expect(link.getAttribute("href")).toBe("/fa/listings/collected?source=sheypoor");
    expect(screen.getByText(messages.viewSource.replace("{source}", "دیوار")).getAttribute("href"))
      .toBe("/fa/listings/collected?source=divar");
  });

  it("keeps run timestamps and counters hidden behind the details toggle", () => {
    const data: IngestionStatusResponse = {
      sources: [
        {
          ...emptyData.sources[0],
          source_status: "enabled",
          last_run: {
            status: "succeeded",
            started_at: "2026-11-25T15:00:00Z",
            finished_at: "2026-11-25T15:02:00Z",
            records_seen: 12,
            listings_created: 3,
            listings_updated: 4,
            listings_marked_gone: 1,
          },
        },
      ],
    };

    render(
      <IngestionStatusPanel
        locale="en"
        messages={getMessages("en").listings.ingestion}
        data={data}
      />,
    );

    // Compact status row: source status + last-run pill, always visible.
    expect(screen.getByText("Sheypoor")).toBeTruthy();
    expect(screen.getByText("Enabled")).toBeTruthy();
    expect(screen.getByText(/Succeeded/)).toBeTruthy();

    // Counters and timestamps only inside the collapsed <details> block.
    expect(screen.getByText("More details")).toBeTruthy();
    const details = document.querySelector("details.ingestion-extra");
    expect(details).toBeTruthy();
    expect(details?.textContent).toContain("Records seen");
    expect(details?.textContent).toContain("12");
    expect(details?.textContent).toContain("3");
    expect(details?.textContent).toContain("4");
    expect(details?.textContent).toContain("1");
    expect(screen.getByText("View Sheypoor listings").getAttribute("href"))
      .toBe("/en/listings/collected?source=sheypoor");
  });

  it("shows a translated error without exposing backend details", () => {
    render(
      <IngestionStatusPanel
        locale="fa"
        messages={messages}
        data={null}
        error={messages.unavailable}
      />,
    );

    expect(screen.getByRole("alert").textContent).toBe(messages.unavailable);
    expect(screen.queryByText("INTERNAL_SECRET_ERROR")).toBeNull();
  });
});
