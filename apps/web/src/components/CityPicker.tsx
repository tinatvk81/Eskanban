"use client";

import { useEffect, useState } from "react";

type City = {
  id: number;
  code: string;
  name: string;
  province_id: number;
  province_name: string;
};

type Props = {
  idPrefix?: string;
  initialCityId: number | null;
  value: number | null;
  onChange: (id: number | null) => void;
  label: string;
  placeholder: string;
  searching: string;
  noResults: string;
  cityCodeLabel: string;
  selectedCityIdLabel: string;
};

function normalizeDigits(value: string) {
  return value.replace(/[۰-۹٠-٩]/g, (digit) => {
    const fa = "۰۱۲۳۴۵۶۷۸۹";
    const ar = "٠١٢٣٤٥٦٧٨٩";
    const index = fa.indexOf(digit);
    if (index >= 0) return String(index);
    const arabicIndex = ar.indexOf(digit);
    return arabicIndex >= 0 ? String(arabicIndex) : digit;
  });
}

function cityText(city: City) {
  return `${city.name}، ${city.province_name} (${city.code})`;
}

export function CityPicker({
  idPrefix = "convert",
  initialCityId,
  value,
  onChange,
  label,
  placeholder,
  searching,
  noResults,
  cityCodeLabel,
  selectedCityIdLabel,
}: Props) {
  const [text, setText] = useState("");
  const [results, setResults] = useState<City[]>([]);
  const [loading, setLoading] = useState(false);
  const [open, setOpen] = useState(false);

  // Show the existing city when the conversion form opens with a city_id.
  useEffect(() => {
    if (initialCityId === null || value !== initialCityId) return;

    let cancelled = false;
    const controller = new AbortController();

    async function loadInitialCity() {
      try {
        const response = await fetch(`/api/geo/cities/${initialCityId}`, {
          signal: controller.signal,
          cache: "no-store",
        });
        if (!response.ok) return;

        const city = (await response.json()) as City;
        if (!cancelled) setText(cityText(city));
      } catch {
        // Keep the selected internal ID; the user can still search and select again.
      }
    }

    void loadInitialCity();

    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [initialCityId, value]);

  useEffect(() => {
    const query = normalizeDigits(text.trim());

    if (!query || value !== null) {
      setResults([]);
      setLoading(false);
      return;
    }

    let cancelled = false;
    const controller = new AbortController();

    const timer = window.setTimeout(async () => {
      setLoading(true);
      try {
        const response = await fetch(
          `/api/geo/cities?q=${encodeURIComponent(query)}&limit=30`,
          { signal: controller.signal, cache: "no-store" },
        );

        if (!response.ok) throw new Error("city_search_failed");

        const cities = (await response.json()) as City[];
        if (!cancelled) {
          setResults(cities);
          setOpen(true);
        }
      } catch {
        if (!cancelled && !controller.signal.aborted) {
          setResults([]);
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }, 250);

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [text, value]);

  function selectCity(city: City) {
    onChange(city.id);
    setText(cityText(city));
    setResults([]);
    setOpen(false);
  }

  function changeText(next: string) {
    setText(next);
    onChange(null);
    setResults([]);
    setLoading(Boolean(next.trim()));
    setOpen(true);
  }

  return (
    <div className="files-field" style={{ position: "relative" }}>
      <label htmlFor={`${idPrefix}-city-picker`}>{label}</label>
      <input
        id={`${idPrefix}-city-picker`}
        type="text"
        autoComplete="off"
        value={text}
        placeholder={placeholder}
        onChange={(event) => changeText(event.target.value)}
        onFocus={() => {
          if (text.trim() && value === null) setOpen(true);
        }}
        aria-autocomplete="list"
        aria-expanded={open && results.length > 0}
        aria-controls={`${idPrefix}-city-results`}
      />

      {loading ? <small>{searching}</small> : null}

      {open && !loading && text.trim() && results.length === 0 ? (
        <small>{noResults}</small>
      ) : null}

      {open && results.length > 0 ? (
        <div
          id={`${idPrefix}-city-results`}
          role="listbox"
          style={{
            position: "absolute",
            zIndex: 20,
            insetInline: 0,
            top: "100%",
            maxHeight: 240,
            overflowY: "auto",
            background: "var(--surface, white)",
            border: "1px solid var(--border, #ccc)",
            borderRadius: 8,
            boxShadow: "0 4px 12px #0002",
          }}
        >
          {results.map((city) => (
            <button
              key={city.id}
              type="button"
              role="option"
              aria-selected={value === city.id}
              onClick={() => selectCity(city)}
              style={{
                display: "flex",
                flexDirection: "column",
                alignItems: "stretch",
                width: "100%",
                padding: "10px 12px",
                textAlign: "start",
                border: 0,
                borderBottom: "1px solid var(--border, #eee)",
                background: "transparent",
                cursor: "pointer",
              }}
            >
              <span>{city.name}، {city.province_name}</span>
              <small>{cityCodeLabel}: {city.code}</small>
            </button>
          ))}
        </div>
      ) : null}

      {value !== null ? (
        <small>{selectedCityIdLabel}: {value}</small>
      ) : null}
    </div>
  );
}
