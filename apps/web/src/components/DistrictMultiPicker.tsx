"use client";

import { useEffect, useMemo, useRef, useState } from "react";

type Mode = "include" | "exclude";

export type DistrictMultiPickerLabels = {
  searchPlaceholder: string;
  selectCityFirst: string;
  loading: string;
  noResults: string;
  alreadyAddedTag: string;
  includeLabel: string;
  excludeLabel: string;
};

const DEFAULT_LABELS: DistrictMultiPickerLabels = {
  searchPlaceholder: "نام محله را جستجو کنید...",
  selectCityFirst: "اول یک شهر انتخاب کنید",
  loading: "در حال بارگذاری محله‌ها...",
  noResults: "محله‌ای یافت نشد",
  alreadyAddedTag: "اضافه شده",
  includeLabel: "همیشه باش (Include)",
  excludeLabel: "حذف کن (Exclude)",
};

type Props = {
  cityId: number | null;
  districts: string[];
  districtsLoading: boolean;
  /** Normalized (trim + toLocaleLowerCase) districts already added for the current city. */
  alreadyAdded: Set<string>;
  /** Called the moment the user picks a suggestion - picking IS adding, there is no separate "Add" step. */
  onPick: (district: string) => void;
  /** Whether to show the Include/Exclude pill toggle above the search box. */
  showModeToggle?: boolean;
  mode?: Mode;
  onModeChange?: (mode: Mode) => void;
  labels?: Partial<DistrictMultiPickerLabels>;
};

function normalize(value: string) {
  return value.trim().toLocaleLowerCase();
}

export function DistrictMultiPicker({
  cityId,
  districts,
  districtsLoading,
  alreadyAdded,
  onPick,
  showModeToggle = true,
  mode = "include",
  onModeChange,
  labels,
}: Props) {
  const t = { ...DEFAULT_LABELS, ...labels };
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(-1);
  const containerRef = useRef<HTMLDivElement>(null);
  const listRef = useRef<HTMLDivElement>(null);

  // Reset the search box whenever the city changes.
  useEffect(() => {
    setQuery("");
    setOpen(false);
    setActiveIndex(-1);
  }, [cityId]);

  // Close the dropdown on outside clicks.
  useEffect(() => {
    function handleOutsidePointer(event: PointerEvent) {
      const target = event.target;
      if (!(target instanceof Node)) return;
      if (containerRef.current?.contains(target)) return;
      setOpen(false);
    }

    document.addEventListener("pointerdown", handleOutsidePointer);
    return () => document.removeEventListener("pointerdown", handleOutsidePointer);
  }, []);

  const filtered = useMemo(() => {
    const normalizedQuery = normalize(query);
    const list = normalizedQuery
      ? districts.filter((district) => normalize(district).includes(normalizedQuery))
      : districts;
    return list.slice(0, 50);
  }, [districts, query]);

  useEffect(() => {
    if (activeIndex >= 0) {
      document
        .getElementById(`district-multi-option-${activeIndex}`)
        ?.scrollIntoView({ block: "nearest" });
    }
  }, [activeIndex]);

  const disabled = cityId === null;

  function pick(district: string) {
    if (alreadyAdded.has(normalize(district))) return;
    onPick(district);
    setQuery("");
    setActiveIndex(-1);
    // The dropdown stays open so several districts can be added back-to-back.
  }

  function handleKeyDown(event: React.KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Escape") {
      setOpen(false);
      setActiveIndex(-1);
      return;
    }

    if (event.key === "ArrowDown") {
      event.preventDefault();
      if (!open) {
        setOpen(true);
        return;
      }
      if (filtered.length > 0) {
        setActiveIndex((current) => (current >= filtered.length - 1 ? 0 : current + 1));
      }
      return;
    }

    if (event.key === "ArrowUp") {
      event.preventDefault();
      if (filtered.length > 0) {
        setActiveIndex((current) => (current <= 0 ? filtered.length - 1 : current - 1));
      }
      return;
    }

    if (event.key === "Enter" && open && activeIndex >= 0 && filtered[activeIndex]) {
      event.preventDefault();
      pick(filtered[activeIndex]);
    }
  }

  return (
    <div className="district-multi-picker">
      {showModeToggle ? (
        <div className="district-mode-toggle" role="group" aria-label="neighborhood preference mode">
          <button
            type="button"
            className={mode === "include" ? "is-active is-include" : ""}
            onClick={() => onModeChange?.("include")}
          >
            {t.includeLabel}
          </button>
          <button
            type="button"
            className={mode === "exclude" ? "is-active is-exclude" : ""}
            onClick={() => onModeChange?.("exclude")}
          >
            {t.excludeLabel}
          </button>
        </div>
      ) : null}

      <div ref={containerRef} className="files-field files-autocomplete">
        <input
          type="text"
          value={query}
          disabled={disabled}
          placeholder={disabled ? t.selectCityFirst : t.searchPlaceholder}
          autoComplete="off"
          maxLength={80}
          role="combobox"
          aria-autocomplete="list"
          aria-haspopup="listbox"
          aria-expanded={open}
          aria-controls="district-multi-options"
          aria-activedescendant={
            activeIndex >= 0 ? `district-multi-option-${activeIndex}` : undefined
          }
          onFocus={() => {
            if (!disabled) setOpen(true);
          }}
          onChange={(event) => {
            setQuery(event.target.value);
            setOpen(true);
            setActiveIndex(-1);
          }}
          onKeyDown={handleKeyDown}
        />

        {open && !disabled ? (
          <div
            id="district-multi-options"
            ref={listRef}
            className="files-autocomplete-options"
            role="listbox"
          >
            {districtsLoading ? (
              <p className="files-autocomplete-loading">{t.loading}</p>
            ) : filtered.length === 0 ? (
              <p className="files-autocomplete-status">{t.noResults}</p>
            ) : (
              filtered.map((district, index) => {
                const added = alreadyAdded.has(normalize(district));
                return (
                  <button
                    key={district}
                    id={`district-multi-option-${index}`}
                    type="button"
                    role="option"
                    aria-selected={added}
                    disabled={added}
                    className={index === activeIndex ? "is-active" : ""}
                    onMouseDown={(event) => event.preventDefault()}
                    onClick={() => pick(district)}
                  >
                    <span>{district}</span>
                    {added ? <small>{t.alreadyAddedTag}</small> : null}
                  </button>
                );
              })
            )}
          </div>
        ) : null}
      </div>
    </div>
  );
}
