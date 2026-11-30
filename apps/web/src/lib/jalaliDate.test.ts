import { describe, expect, it } from "vitest";
import { gregorianToJalali, jalaliToGregorian } from "./jalaliDate";

describe("Jalali date conversion", () => {
  it("converts known Jalali dates to Gregorian and back", () => {
    expect(jalaliToGregorian("۱۴۰۵/۰۹/۰۷")).toBe("2026-11-28");
    expect(gregorianToJalali("2026-11-28")).toBe("1405/09/07");
    expect(jalaliToGregorian("1404/01/01")).toBe("2025-03-21");
  });

  it("rejects malformed and out-of-range dates", () => {
    expect(jalaliToGregorian("۱۴۰۵/۱۳/۰۱")).toBeNull();
    expect(jalaliToGregorian("not-a-date")).toBeNull();
  });
});
