"use client";

import { useRef } from "react";
import DatePicker, { type Value } from "react-multi-date-picker";
import DateObject from "react-date-object";
import persian from "react-date-object/calendars/persian";
import persian_fa from "react-date-object/locales/persian_fa";
import gregorian from "react-date-object/calendars/gregorian";
import gregorian_en from "react-date-object/locales/gregorian_en";
import "react-multi-date-picker/styles/backgrounds/bg-dark.css";

type Props = {
  locale: string;
  name: string;
  label: string;
  value: string; // ISO yyyy-mm-dd (میلادی) یا خالی
  placeholder: string;
  autoSubmit?: boolean;
};

function toIso(dateObject: DateObject | null): string {
  if (!dateObject) return "";
  return dateObject.convert(gregorian, gregorian_en).format("YYYY-MM-DD");
}

export function JalaliDateField({
  locale,
  name,
  label,
  value,
  placeholder,
  autoSubmit = true,
}: Props) {
  const hiddenRef = useRef<HTMLInputElement>(null);

  if (locale !== "fa") {
    return (
      <label className="files-field">
        <span>{label}</span>
        <input
          type="date"
          name={name}
          defaultValue={value}
          onChange={(event) => {
            if (autoSubmit) event.currentTarget.form?.requestSubmit();
          }}
        />
      </label>
    );
  }

  const initialValue = value
    ? new DateObject({ date: value, calendar: gregorian, locale: gregorian_en }).convert(
        persian,
        persian_fa,
      )
    : undefined;

  return (
    <div className="files-field jalali-date-field">
      <span>{label}</span>
      <DatePicker
        calendar={persian}
        locale={persian_fa}
        value={initialValue}
        format="YYYY/MM/DD"
        placeholder={placeholder}
        calendarPosition="bottom-right"
        inputClass="jalali-date-input"
        onChange={(dateObject: Value) => {
          const iso = toIso(dateObject as DateObject | null);
          if (hiddenRef.current) {
            hiddenRef.current.value = iso;
            if (autoSubmit) hiddenRef.current.form?.requestSubmit();
          }
        }}
      />
      <input ref={hiddenRef} type="hidden" name={name} defaultValue={value} />
    </div>
  );
}
