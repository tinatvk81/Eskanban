"use client";

import { useCallback, useEffect, useState } from "react";
import { CityPicker } from "@/components/CityPicker";
import type { Messages } from "@/i18n/messages/types";
import { fetchAllCollectedDistricts } from "@/lib/collectedDistricts";
type PreferenceMode = "include" | "exclude";

type Preference = {
  city_id: number;
  city_name: string;
  district: string;
  mode: PreferenceMode;
};

type DistrictOption = {
  city_id: number;
  city_name: string;
  district: string;
  mode: PreferenceMode;
};

type Props = {
  messages: Messages["neighborhoodPreferences"];
};

export function NeighborhoodPreferences({ messages: t }: Props) {
  const [items, setItems] = useState<Preference[]>([]);
  const [selectedCityId, setSelectedCityId] = useState<number | null>(null);
  const [cityPickerKey, setCityPickerKey] = useState(0);
  const [districts, setDistricts] = useState<string[]>([]);
  const [selectedDistrict, setSelectedDistrict] = useState("");
  const [mode, setMode] = useState<PreferenceMode>("include");

  const [loading, setLoading] = useState(true);
  const [districtsLoading, setDistrictsLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [loadError, setLoadError] = useState(false);
  const [saveError, setSaveError] = useState(false);
  const [saved, setSaved] = useState(false);
  const [notice, setNotice] = useState("");

useEffect(() => {
  if (selectedCityId === null) {
    setDistricts([]);
    setSelectedDistrict("");
    return;
  }

  const controller = new AbortController();

  async function loadDistricts() {
    setDistrictsLoading(true);
    setDistricts([]);
    setSelectedDistrict("");

    try {
      const options = await fetchAllCollectedDistricts(
        selectedCityId!,
        controller.signal,
      );

      if (!controller.signal.aborted) {
        setDistricts(options);
      }
    } catch {
      if (!controller.signal.aborted) setLoadError(true);
    } finally {
      if (!controller.signal.aborted) setDistrictsLoading(false);
    }
  }

  void loadDistricts();
  return () => controller.abort();
}, [selectedCityId]);

  useEffect(() => {
    if (selectedCityId === null) {
      const cityId = selectedCityId;
      setDistricts([]);
      setSelectedDistrict("");
      return;
    }

    const controller = new AbortController();

    async function loadDistricts() {
      setDistrictsLoading(true);
      setDistricts([]);
      setSelectedDistrict("");

      try {
        const response = await fetch(
          `/api/listings/collected/districts?city_id=${selectedCityId}`,
          {
            method: "GET",
            cache: "no-store",
            signal: controller.signal,
          },
        );

        if (!response.ok) throw new Error("districts_load_failed");

        const payload = (await response.json()) as unknown;
        setDistricts(
          Array.isArray(payload)
            ? payload.filter((item): item is string => typeof item === "string")
            : [],
        );
      } catch {
        if (!controller.signal.aborted) setLoadError(true);
      } finally {
        if (!controller.signal.aborted) setDistrictsLoading(false);
      }
    }

    void loadDistricts();
    return () => controller.abort();
  }, [selectedCityId]);

  const addPreference = useCallback(() => {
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
        item.district.trim().toLocaleLowerCase() ===
          selectedDistrict.trim().toLocaleLowerCase(),
    );

    if (duplicate) {
      setNotice(t.duplicate);
      return;
    }

    setItems((previous) => [
      ...previous,
      {
        city_id: selectedCityId,
        city_name: "",
        district: selectedDistrict,
        mode,
      },
    ]);

    setSelectedDistrict("");
  }, [items, mode, selectedCityId, selectedDistrict, t]);

  function removePreference(index: number) {
    setItems((previous) => previous.filter((_, itemIndex) => itemIndex !== index));
    setSaved(false);
    setNotice("");
  }

  function changeMode(index: number, nextMode: PreferenceMode) {
    setItems((previous) =>
      previous.map((item, itemIndex) =>
        itemIndex === index ? { ...item, mode: nextMode } : item,
      ),
    );
    setSaved(false);
  }

  function clearCity() {
    setSelectedCityId(null);
    setSelectedDistrict("");
    setDistricts([]);
    setCityPickerKey((previous) => previous + 1);
  }

  async function savePreferences() {
    setSaving(true);
    setSaveError(false);
    setSaved(false);
    setNotice("");

    try {
      const response = await fetch("/api/listings/neighborhood-preferences", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          items: items.map(({ city_id, district, mode }) => ({
            city_id,
            district,
            mode,
          })),
        }),
      });

      if (!response.ok) throw new Error("preferences_save_failed");

      const payload = (await response.json()) as { items?: Preference[] };
      if (Array.isArray(payload.items)) setItems(payload.items);

      setSaved(true);
    } catch {
      setSaveError(true);
    } finally {
      setSaving(false);
    }
  }

  const cityGroups = new Map<number, { name: string; items: Array<{ item: Preference; index: number }> }>();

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
      <section className="neighborhood-panel" aria-labelledby="neighborhood-add-title">
        <h2 id="neighborhood-add-title">{t.cityLabel}</h2>

        <div className="neighborhood-form-grid">
          <div className="neighborhood-city-picker">
            <CityPicker
              key={cityPickerKey}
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
              <label htmlFor="neighborhood-district">{t.districtLabel}</label>
              <select
                id="neighborhood-district"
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

          <div className="files-field">
            <label htmlFor="neighborhood-mode">{t.modeLabel}</label>
            <select
              id="neighborhood-mode"
              value={mode}
              onChange={(event) => setMode(event.target.value as PreferenceMode)}
            >
              <option value="include">{t.include}</option>
              <option value="exclude">{t.exclude}</option>
            </select>
          </div>
        </div>

        <div className="files-actions neighborhood-actions">
          <button
            type="button"
            className="files-btn files-btn--primary"
            onClick={addPreference}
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

      <section className="neighborhood-panel" aria-labelledby="neighborhood-list-title">
        <div className="neighborhood-list-heading">
          <h2 id="neighborhood-list-title">{t.title}</h2>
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
                      <select
                        aria-label={`${item.district} preference`}
                        value={item.mode}
                        onChange={(event) =>
                          changeMode(index, event.target.value as PreferenceMode)
                        }
                      >
                        <option value="include">{t.include}</option>
                        <option value="exclude">{t.exclude}</option>
                      </select>
                      <button
                        type="button"
                        className="files-btn neighborhood-remove"
                        onClick={() => removePreference(index)}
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
            onClick={savePreferences}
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
