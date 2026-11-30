"use client";

import { useEffect, useRef, useState } from "react";

type City = {
  id: number;
  name: string;
  province_id: number;
  province_name: string;
};

type Props = {
  initialCityId: number | null;
  label: string;
  placeholder: string;
  searching: string;
  noResults: string;
  clearLabel: string;
  selectedLabel: string;
};

export function CollectedCityFilter({
  initialCityId,
  label,
  placeholder,
  searching,
  noResults,
  clearLabel,
  selectedLabel,
}: Props) {
  const [query, setQuery] = useState("");
  const [cityId, setCityId] = useState<number | null>(initialCityId);
  const [results, setResults] = useState<City[]>([]);
  const [loading, setLoading] = useState(false);
  const [open, setOpen] = useState(false);

  const rootRef = useRef<HTMLDivElement>(null);
  const requestRef = useRef<AbortController | null>(null);
  const interactedRef = useRef(false);

  // Restore the selected city's display name after page reload/navigation.
  useEffect(() => {
    if (initialCityId === null) return;

    const controller = new AbortController();

    async function loadSelectedCity() {
      try {
        const response = await fetch(
          `/api/geo/cities/${initialCityId}`,
          {
            cache: "no-store",
            signal: controller.signal,
          },
        );

        if (!response.ok) return;

        const city: City = await response.json();

        if (
          !controller.signal.aborted &&
          !interactedRef.current &&
          city.id === initialCityId
        ) {
          setCityId(city.id);
          setQuery(`${city.name}، ${city.province_name}`);
        }
      } catch (error) {
        if (
          !(error instanceof DOMException && error.name === "AbortError")
        ) {
          // Keep the selected ID even if its display name cannot be loaded.
        }
      }
    }

    void loadSelectedCity();

    return () => controller.abort();
  }, [initialCityId]);

  // Search cities while the autocomplete is open.
  useEffect(() => {
    if (!open) return;

    const timer = window.setTimeout(async () => {
      requestRef.current?.abort();

      const controller = new AbortController();
      requestRef.current = controller;

      setLoading(true);

      try {
        const params = new URLSearchParams({
          limit: "30",
          offset: "0",
        });

        if (query.trim()) {
          params.set("q", query.trim());
        }

        const response = await fetch(
          `/api/geo/cities?${params.toString()}`,
          {
            cache: "no-store",
            signal: controller.signal,
          },
        );

        if (!response.ok) {
          if (!controller.signal.aborted) setResults([]);
          return;
        }

        const data: City[] = await response.json();

        if (!controller.signal.aborted) {
          setResults(Array.isArray(data) ? data : []);
        }
      } catch (error) {
        if (
          !(error instanceof DOMException && error.name === "AbortError")
        ) {
          setResults([]);
        }
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }, query.trim() ? 250 : 0);

    return () => {
      window.clearTimeout(timer);
      requestRef.current?.abort();
    };
  }, [open, query]);

  // Close the autocomplete when clicking outside it.
  useEffect(() => {
    function handleOutside(event: PointerEvent) {
      if (
        event.target instanceof Node &&
        !rootRef.current?.contains(event.target)
      ) {
        setOpen(false);
      }
    }

    document.addEventListener("pointerdown", handleOutside);

    return () => {
      document.removeEventListener("pointerdown", handleOutside);
    };
  }, []);

  function selectCity(city: City) {
    interactedRef.current = true;

    setCityId(city.id);
    setQuery(`${city.name}، ${city.province_name}`);
    setOpen(false);
    setResults([]);
  }

  function clearCity() {
    interactedRef.current = true;

    setCityId(null);
    setQuery("");
    setResults([]);
    setOpen(false);
  }

  return (
    <div
      ref={rootRef}
      className="files-field files-autocomplete"
    >
      <label htmlFor="collected-city">{label}</label>

      <input
        id="collected-city"
        type="text"
        value={query}
        placeholder={placeholder}
        autoComplete="off"
        maxLength={100}
        role="combobox"
        aria-expanded={open}
        aria-controls="collected-city-options"
        onFocus={() => setOpen(true)}
        onChange={(event) => {
          interactedRef.current = true;

          setQuery(event.target.value);
          setCityId(null);
          setOpen(true);
        }}
      />

      {cityId !== null ? (
        <input
          type="hidden"
          name="city_id"
          value={cityId}
        />
      ) : null}

      {cityId !== null ? (
        <button
          type="button"
          className="files-link"
          onClick={clearCity}
        >
          {clearLabel}
        </button>
      ) : null}

      {open ? (
        <div
          id="collected-city-options"
          className="files-autocomplete-list"
          role="listbox"
        >
          {loading ? (
            <p className="files-muted">{searching}</p>
          ) : results.length ? (
            results.map((city) => (
              <button
                type="button"
                role="option"
                aria-selected={cityId === city.id}
                key={city.id}
                className="files-autocomplete-option"
                onClick={() => selectCity(city)}
              >
                {city.name}، {city.province_name}
              </button>
            ))
          ) : (
            <p className="files-muted">{noResults}</p>
          )}
        </div>
      ) : null}

      {cityId !== null && !query ? (
        <span className="files-muted">
          {selectedLabel}: {cityId}
        </span>
      ) : null}
    </div>
  );
}
