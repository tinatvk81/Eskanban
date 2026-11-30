"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { gregorianToJalali, jalaliToGregorian, toPersianDigits } from "@/lib/jalaliDate";

type Props = {
  locale: string;
  name: string;
  label: string;
  value: string;
  placeholder: string;
};

const MONTHS = [
  "فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
  "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند",
];
const WEEKDAYS = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"];

function todayIso(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
}

function splitJalali(value: string): { year: number; month: number; day: number } | null {
  const match = /^(\d{4})\/(\d{2})\/(\d{2})$/.exec(value);
  if (!match) return null;
  return { year: Number(match[1]), month: Number(match[2]), day: Number(match[3]) };
}

function monthLength(year: number, month: number): number {
  for (let day = 31; day >= 29; day--) {
    if (jalaliToGregorian(`${year}/${String(month).padStart(2, "0")}/${String(day).padStart(2, "0")}`)) return day;
  }
  return 28;
}

function monthStartOffset(year: number, month: number): number {
  const firstDay = jalaliToGregorian(`${year}/${String(month).padStart(2, "0")}/01`);
  if (!firstDay) return 0;
  const [gy, gm, gd] = firstDay.split("-").map(Number);
  return (new Date(Date.UTC(gy, gm - 1, gd)).getUTCDay() + 1) % 7;
}

export function JalaliDateField({ locale, name, label, value, placeholder }: Props) {
  const initialJalali = locale === "fa" && value ? gregorianToJalali(value) : "";
  const initialParts = splitJalali(initialJalali);
  const todayJalali = splitJalali(gregorianToJalali(todayIso())) ?? { year: 1405, month: 1, day: 1 };
  const [selected, setSelected] = useState(initialJalali);
  const [gregorianValue, setGregorianValue] = useState(value);
  const [visibleYear, setVisibleYear] = useState(initialParts?.year ?? todayJalali.year);
  const [visibleMonth, setVisibleMonth] = useState(initialParts?.month ?? todayJalali.month);
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (event: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) setOpen(false);
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  const days = useMemo(() => {
    const count = monthLength(visibleYear, visibleMonth);
    const offset = monthStartOffset(visibleYear, visibleMonth);
    return [
      ...Array.from({ length: offset }, () => null),
      ...Array.from({ length: count }, (_, index) => index + 1),
    ];
  }, [visibleYear, visibleMonth]);

  const moveMonth = (delta: number) => {
    const date = new Date(visibleYear, visibleMonth - 1 + delta, 1);
    setVisibleYear(date.getFullYear());
    setVisibleMonth(date.getMonth() + 1);
  };

  if (locale !== "fa") {
    return (
      <label className="files-field">
        <span>{label}</span>
        <input
          type="date"
          name={name}
          value={gregorianValue}
          onChange={(event) => setGregorianValue(event.target.value)}
        />
      </label>
    );
  }

  const selectedGregorian = jalaliToGregorian(selected) ?? "";

  return (
    <div className="files-field jalali-date-field" ref={rootRef}>
      <span>{label}</span>
      <div className="jalali-date-control">
        <button
          type="button"
          className="jalali-date-trigger"
          aria-label={label}
          aria-haspopup="dialog"
          aria-expanded={open}
          onClick={() => setOpen((current) => !current)}
        >
          <span className={selected ? "" : "jalali-date-placeholder"}>
            {selected ? toPersianDigits(selected) : placeholder}
          </span>
          <svg viewBox="0 0 24 24" aria-hidden="true" className="jalali-calendar-icon">
            <rect x="3" y="5" width="18" height="16" rx="2" />
            <path d="M16 3v4M8 3v4M3 10h18" />
          </svg>
        </button>
        {selected ? (
          <button type="button" className="jalali-date-clear" aria-label="پاک کردن تاریخ" onClick={() => setSelected("")}>×</button>
        ) : null}
      </div>
      <input type="hidden" name={name} value={selectedGregorian} />

      {open ? (
        <div className="jalali-calendar" role="dialog" aria-label="انتخاب تاریخ شمسی" dir="rtl">
          <div className="jalali-calendar-header">
            <button type="button" onClick={() => moveMonth(1)} aria-label="ماه بعد">‹</button>
            <strong>{MONTHS[visibleMonth - 1]} {toPersianDigits(String(visibleYear))}</strong>
            <button type="button" onClick={() => moveMonth(-1)} aria-label="ماه قبل">›</button>
          </div>
          <div className="jalali-calendar-grid jalali-calendar-weekdays">
            {WEEKDAYS.map((day) => <span key={day}>{day.slice(0, 1)}</span>)}
          </div>
          <div className="jalali-calendar-grid">
            {days.map((day, index) => {
              if (day === null) return <span className="jalali-calendar-empty" key={`empty-${index}`} />;
              const jalali = `${visibleYear}/${String(visibleMonth).padStart(2, "0")}/${String(day).padStart(2, "0")}`;
              const isSelected = selected === jalali;
              const isToday = todayJalali.year === visibleYear && todayJalali.month === visibleMonth && todayJalali.day === day;
              return (
                <button
                  type="button"
                  key={jalali}
                  className={`jalali-calendar-day${isSelected ? " is-selected" : ""}${isToday ? " is-today" : ""}`}
                  aria-pressed={isSelected}
                  onClick={() => { setSelected(jalali); setOpen(false); }}
                >
                  {toPersianDigits(String(day))}
                </button>
              );
            })}
          </div>
          <div className="jalali-calendar-footer">
            <button type="button" onClick={() => { setVisibleYear(todayJalali.year); setVisibleMonth(todayJalali.month); }}>
              رفتن به امروز
            </button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
