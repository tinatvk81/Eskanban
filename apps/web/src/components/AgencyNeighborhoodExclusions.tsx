"use client";

import { useEffect, useState } from "react";
import { CityPicker } from "@/components/CityPicker";
import type { Messages } from "@/i18n/messages/types";

type Exclusion = {
  city_id: number;
  city_name: string;
  district: string;
};

type Props = {
  messages: Messages["agencyNeighborhoodExclusions"];
};

type City = {
  id: number;
  name: string;
};

function normalizeDistrict(value: string) {
  return value.trim().toLocaleLowerCase();
}

export function AgencyNeighborhoodExclusions({ messages: t }: Props) {
  const [items, setItems] = useState<Exclusion[]>([]);
  const [selectedCityId, setSelectedCityId] = useState<number | null>(null);
  const [selectedCityName, setSelectedCityName] = useState("");
  const [districts, setDistricts] = useState<string[]>([]);
  const [selectedDistrict, setSelectedDistrict] = useState("");
  const [pickerKey, setPickerKey] = useState(0);

  const [loading, setLoading] = useState(true);
  const [districtsLoading, setDistrictsLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [loadError, setLoadError] = useState(false);
  const [saveError, setSaveError] = useState(false);
  const [saved, setSaved] = useState(false);
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const controller = new AbortController();

    async function loadExclusions() {
      setLoading(true);
      setLoadError(false);

      try {
        const response = await fetch("/api/listings/agency-neighborhood-exclusions", {
          method: "GET",
          cache: "no-store",
          signal: controller.signal,
        });

        if (!response.ok) throw new Error("agency_exclusions_load_failed");

        const payload = (await response.json()) as { items?: Exclusion[] };
        setItems(Array.isArray(payload.items) ? payload.items : []);
      } catch {
        if (!controller.signal.aborted) setLoadError(true);
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }

    void loadExclusions();
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (selectedCityId === null) {
      setDistricts([]);
      setSelectedDistrict("");
      setSelectedCityName("");
      return;
    }

    const controller = new AbortController();

    async function loadCityAndDistricts() {
      setDistrictsLoading(true);
      setDistricts([]);
      setSelectedDistrict("");

      try {
        const [cityResponse, districtsResponse] = await Promise.all([
          fetch(`/api/geo/cities/${selectedCityId}`, {
            cache: "no-store",
            signal: controller.signal,
          }),
          fetch(`/api/listings/collected/districts?city_id=${selectedCityId}`, {
            cache: "no-store",
            signal: controller.signal,
          }),
        ]);

        if (!districtsResponse.ok) throw new Error("districts_load_failed");

        if (cityResponse.ok) {
          const city = (await cityResponse.json()) as City;
          if (!controller.signal.aborted) setSelectedCityName(city.name);
        }

        const payload = (await districtsResponse.json()) as unknown;
        if (!controller.signal.aborted) {
          setDistricts(
            Array.isArray(payload)
              ? payload.filter((item): item is string => typeof item === "string")
              : [],
          );
        }
      } catch {
        if (!controller.signal.aborted) setLoadError(true);
      } finally {
        if (!controller.signal.aborted) setDistrictsLoading(false);
      }
    }

    void loadCityAndDistricts();
    return () => controller.abort();
  }, [selectedCityId]);

  function addExclusion() {
    setNotice("");
    setSaved(false);

    if (selectedCityId === null) {
      setNotice(t.selectCityFirst);
      return;
    }

    if (!selectedDistrict) {
      setNotice(t.selectDistrictFirst);
      return;
    }

    const duplicate = items.some(
      (item) =>
        item.city_id === selectedCityId &&
        normalizeDistrict(item.district) === normalizeDistrict(selectedDistrict),
    );

    if (duplicate) {
      setNotice(t.duplicate);
      return;
    }

    setItems((previous) => [
      ...previous,
      {
        city_id: selectedCityId,
        city_name: selectedCityName || `#${selectedCityId}`,
        district: selectedDistrict,
      },
    ]);
    setSelectedDistrict("");
  }

  function removeExclusion(index: number) {
    setItems((previous) => previous.filter((_, itemIndex) => itemIndex !== index));
    setSaved(false);
    setNotice("");
  }

  function clearCity() {
    setSelectedCityId(null);
    setSelectedDistrict("");
    setDistricts([]);
    setPickerKey((previous) => previous + 1);
  }

  async function saveExclusions() {
    setSaving(true);
    setSaveError(false);
    setSaved(false);
    setNotice("");

    try {
      const response = await fetch("/api/listings/agency-neighborhood-exclusions", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          items: items.map(({ city_id, district }) => ({ city_id, district })),
        }),
      });

      if (!response.ok) throw new Error("agency_exclusions_save_failed");

      const payload = (await response.json()) as { items?: Exclusion[] };
      if (Array.isArray(payload.items)) setItems(payload.items);

      setSaved(true);
    } catch {
      setSaveError(true);
    } finally {
      setSaving(false);
    }
  }

  const cityGroups = new Map<number, {
    name: string;
    items: Array<{ item: Exclusion; index: number }>;
  }>();

  items.forEach((item, index) => {
    const group = cityGroups.get(item.city_id);

    if (group) {
      group.items.push({ item, index });
    } else {
      cityGroups.set(item.city_id, {
        name: item.city_name || `#${item.city_id}`,
        items: [{ item, index }],
      });
    }
  });

  return (
    <section className="neighborhood-page">
      <section className="neighborhood-panel" aria-labelledby="agency-exclusions-add-title">
        <h2 id="agency-exclusions-add-title">{t.title}</h2>
        <p className="neighborhood-hint">{t.intro}</p>

        <div className="neighborhood-form-grid">
          <div className="neighborhood-city-picker">
            <CityPicker
              key={pickerKey}
              idPrefix="agency-neighborhood"
              initialCityId={null}
              value={selectedCityId}
              onChange={(id) => {
                setSelectedCityId(id);
                setSelectedDistrict("");
                setNotice("");
              }}
              label={t.cityLabel}
              placeholder={t.cityPlaceholder}
              searching={t.citySearching}
              noResults={t.cityNoResults}
              cityCodeLabel={t.cityCodeLabel}
              selectedCityIdLabel={t.selectedCityIdLabel}
            />
          </div>

          {selectedCityId !== null ? (
            <div className="files-field">
              <label htmlFor="agency-neighborhood-district">{t.districtLabel}</label>
              <select
                id="agency-neighborhood-district"
                value={selectedDistrict}
                disabled={districtsLoading || districts.length === 0}
                onChange={(event) => {
                  setSelectedDistrict(event.target.value);
                  setNotice("");
                }}
              >
                <option value="">{t.districtPlaceholder}</option>
                {districts.map((district) => (
                  <option key={district} value={district}>{district}</option>
                ))}
              </select>
              {districtsLoading ? (
                <small className="files-field-hint">{t.districtLoading}</small>
              ) : districts.length === 0 ? (
                <small className="files-field-hint">{t.districtEmpty}</small>
              ) : null}
            </div>
          ) : null}
        </div>

        <div className="files-actions neighborhood-actions">
          <button
            type="button"
            className="files-btn files-btn--primary"
            onClick={addExclusion}
            disabled={selectedCityId === null || !selectedDistrict}
          >
            {t.add}
          </button>

          {selectedCityId !== null ? (
            <button type="button" className="files-btn" onClick={clearCity}>
              {t.remove} / {t.cityLabel}
            </button>
          ) : null}
        </div>

        <p className="neighborhood-hint">{t.hint}</p>
        {notice ? <p className="neighborhood-notice" role="status">{notice}</p> : null}
        {loadError ? <p className="alert" role="alert">{t.loadError}</p> : null}
      </section>

      <section className="neighborhood-panel" aria-labelledby="agency-exclusions-list-title">
        <div className="neighborhood-list-heading">
          <h2 id="agency-exclusions-list-title">{t.title}</h2>
          <span className="neighborhood-count">{items.length}</span>
        </div>

        {loading ? (
          <p className="files-muted" role="status">{t.citySearching}</p>
        ) : items.length === 0 ? (
          <p className="files-muted">{t.empty}</p>
        ) : (
          <div className="neighborhood-groups">
            {Array.from(cityGroups.entries()).map(([cityId, group]) => (
              <section className="neighborhood-group" key={cityId}>
                <h3>{group.name}</h3>
                <div className="neighborhood-rules">
                  {group.items.map(({ item, index }) => (
                    <div className="neighborhood-rule" key={`${item.city_id}-${item.district}`}>
                      <span className="neighborhood-rule__name">{item.district}</span>
                      <button
                        type="button"
                        className="files-btn neighborhood-remove"
                        onClick={() => removeExclusion(index)}
                      >
                        {t.remove}
                      </button>
                    </div>
                  ))}
                </div>
              </section>
            ))}
          </div>
        )}

        <div className="files-actions neighborhood-save">
          <button
            type="button"
            className="files-btn files-btn--primary"
            onClick={saveExclusions}
            disabled={loading || saving}
          >
            {saving ? t.saving : t.save}
          </button>
          {saved ? <span className="neighborhood-success" role="status">{t.saved}</span> : null}
          {saveError ? <span className="alert" role="alert">{t.saveError}</span> : null}
        </div>
      </section>
    </section>
  );
}
