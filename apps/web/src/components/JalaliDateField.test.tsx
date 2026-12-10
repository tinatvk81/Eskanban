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

  const dateInput = screen.getByPlaceholderText(
    "تاریخ را انتخاب کنید",
  );

  expect((dateInput as HTMLInputElement).value).toBe("۱۴۰۵/۰۹/۰۷");

  fireEvent.focus(dateInput);
  fireEvent.click(dateInput);

  const calendar = document.querySelector(".rmdp-calendar");
  expect(calendar).not.toBeNull();

  const header = calendar!.querySelector(".rmdp-header-values");
  expect(header?.textContent).toContain("آذر");
  expect(header?.textContent).toContain("۱۴۰۵");

  const firstDay = calendar!.querySelector(
    '[aria-label="Choose یکشنبه آذر ۰۱ of ۱۴۰۵"]',
  );

  expect(firstDay).not.toBeNull();
  fireEvent.click(firstDay!);

  const submittedInput = container.querySelector<HTMLInputElement>(
    'input[name="posted_after"]',
  );

  expect(submittedInput?.value).toBe(
    jalaliToGregorian("1405/09/01"),
  );

  expect(document.querySelector(".rmdp-calendar")).toBeNull();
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
