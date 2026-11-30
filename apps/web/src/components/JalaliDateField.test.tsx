// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { JalaliDateField } from "./JalaliDateField";
import { jalaliToGregorian } from "@/lib/jalaliDate";

describe("JalaliDateField", () => {
  it("lets the user select a Jalali date from the calendar and submits Gregorian ISO", () => {
    const { container } = render(
      <form>
        <JalaliDateField
          locale="fa"
          name="posted_after"
          label="انتشار از تاریخ"
          value="2026-11-28"
          placeholder="تاریخ را انتخاب کنید"
        />
      </form>,
    );

    const trigger = screen.getByRole("button", { name: "انتشار از تاریخ" });
    expect(trigger.textContent).toContain("۱۴۰۵/۰۹/۰۷");
    fireEvent.click(trigger);
    expect(screen.getByRole("dialog", { name: "انتخاب تاریخ شمسی" })).toBeTruthy();
    expect(screen.getByText("آذر ۱۴۰۵")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "۱" }));
    expect(container.querySelector<HTMLInputElement>('input[name="posted_after"]')?.value)
      .toBe(jalaliToGregorian("1405/09/01"));
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("keeps the native Gregorian date input editable in English", () => {
    const { container } = render(
      <JalaliDateField
        locale="en"
        name="posted_after"
        label="Posted after"
        value="2026-11-28"
        placeholder="YYYY/MM/DD"
      />,
    );
    const input = container.querySelector<HTMLInputElement>('input[name="posted_after"]');
    expect(input?.type).toBe("date");
    expect(input?.value).toBe("2026-11-28");
    fireEvent.change(input!, { target: { value: "2026-11-29" } });
    expect(input?.value).toBe("2026-11-29");
  });
});
