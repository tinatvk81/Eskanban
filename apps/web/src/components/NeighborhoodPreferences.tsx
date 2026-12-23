"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { CityPicker } from "@/components/CityPicker";
import { DistrictMultiPicker } from "@/components/DistrictMultiPicker";
import type { Messages } from "@/i18n/messages/types";
import { fetchAllCollectedDistricts } from "@/lib/collectedDistricts";

type PreferenceMode = "include" | "exclude";

type Preference = {
  city_id: number;
  city_name: string;
  district: string;
  mode: PreferenceMode;
};

type Props = {
  messages: Messages["neighborhoodPreferences"];
};

function normalizeDistrict(value: string) {
  return value.trim().toLocaleLowerCase();
}

function rowKey(item: Pick<Preference, "city_id" | "district">) {
  return `${item.city_id}::${normalizeDistrict(item.district)}`;
}

export function NeighborhoodPreferences({ messages: t }: Props) {
  const [items, setItems] = useState<Preference[]>([]);
  const [selectedCityId, setSelectedCityId] = useState<number | null>(null);
  const [selectedCityName, setSelectedCityName] = useState("");
  const [cityPickerKey, setCityPickerKey] = useState(0);
  const [districts, setDistricts] = useState<string[]>([]);
  const [addMode, setAddMode] = useState<PreferenceMode>("include");

  const [loading, setLoading] = useState(true);
  const [districtsLoading, setDistrictsLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [loadError, setLoadError] = useState(false);
  const [saveError, setSaveError] = useState(false);
  const [saved, setSaved] = useState(false);
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const controller = new AbortController();

    async function loadPreferences() {
      setLoading(true);
      setLoadError(false);

      try {
        const response = await fetch("/api/listings/neighborhood-preferences", {
          method: "GET",
          cache: "no-store",
          signal: controller.signal,
        });

        if (!response.ok) throw new Error("preferences_load_failed");

        const payload = (await response.json()) as { items?: Preference[] };
        setItems(Array.isArray(payload.items) ? payload.items : []);
      } catch {
        if (!controller.signal.aborted) setLoadError(true);
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }

    void loadPreferences();
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (selectedCityId === null) {
      setDistricts([]);
      setSelectedCityName("");
      return;
    }

    const cityId = selectedCityId;
    const controller = new AbortController();

    async function loadCityAndDistricts() {
      setDistrictsLoading(true);
      setDistricts([]);

      try {
        const [cityResponse, districtOptions] = await Promise.all([
          fetch(`/api/geo/cities/${cityId}`, {
            cache: "no-store",
            signal: controller.signal,
          }),
          fetchAllCollectedDistricts(cityId, controller.signal),
        ]);

        if (cityResponse.ok) {
          const city = (await cityResponse.json()) as { name: string };
          if (!controller.signal.aborted) setSelectedCityName(city.name);
        }

        if (!controller.signal.aborted) setDistricts(districtOptions);
      } catch {
        if (!controller.signal.aborted) setDistricts([]);
      } finally {
        if (!controller.signal.aborted) setDistrictsLoading(false);
      }
    }

    void loadCityAndDistricts();
    return () => controller.abort();
  }, [selectedCityId]);

  const alreadyAddedForCity = useMemo(() => {
    if (selectedCityId === null) return new Set<string>();
    return new Set(
      items
        .filter((item) => item.city_id === selectedCityId)
        .map((item) => normalizeDistrict(item.district)),
    );
  }, [items, selectedCityId]);

  const addPreference = useCallback(
    (district: string) => {
      setNotice("");
      setSaved(false);

      if (selectedCityId === null) {
        setNotice(t.selectCityFirst);
        return;
      }

      const duplicate = items.some(
        (item) =>
          item.city_id === selectedCityId &&
          normalizeDistrict(item.district) === normalizeDistrict(district),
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
          district,
          mode: addMode,
        },
      ]);
    },
    [addMode, items, selectedCityId, selectedCityName, t],
  );

  function removePreference(index: number) {
    setItems((previous) => previous.filter((_, itemIndex) => itemIndex !== index));
    setSaved(false);
    setNotice("");
  }

  function clearCity() {
    setSelectedCityId(null);
    setSelectedCityName("");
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

  const includeCount = items.filter((item) => item.mode === "include").length;
  const excludeCount = items.length - includeCount;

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

          <div className="neighborhood-district-picker">
            <label>{t.districtLabel}</label>
            <DistrictMultiPicker
              cityId={selectedCityId}
              districts={districts}
              districtsLoading={districtsLoading}
              alreadyAdded={alreadyAddedForCity}
              mode={addMode}
              onModeChange={setAddMode}
              onPick={addPreference}
            />
          </div>
        </div>

        <div className="files-actions neighborhood-actions">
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

        {items.length > 0 ? (
          <p className="neighborhood-summary">
            {includeCount} Include · {excludeCount} Exclude
          </p>
        ) : null}

        {loading ? (
          <p className="files-muted" role="status">{t.citySearching}</p>
        ) : items.length === 0 ? (
          <p className="files-muted">{t.empty}</p>
        ) : (
          <div className="neighborhood-groups">
            {Array.from(cityGroups.entries()).map(([cityId, group]) => {
              const includeItems = group.items.filter(({ item }) => item.mode === "include");
              const excludeItems = group.items.filter(({ item }) => item.mode === "exclude");
              return (
                <section className="neighborhood-group" key={cityId}>
                  <h3>{group.name}</h3>

                  {includeItems.length > 0 ? (
                    <div className="neighborhood-subsection">
                      <h4>{t.include} ({includeItems.length})</h4>
                      <div className="neighborhood-card-grid">
                        {includeItems.map(({ item, index }) => (
                          <div className="neighborhood-card" key={rowKey(item)}>
                            <span>{item.district}</span>
                            <button
                              type="button"
                              className="files-btn neighborhood-recover"
                              onClick={() => removePreference(index)}
                            >
                              {t.remove}
                            </button>
                          </div>
                        ))}
                      </div>
                    </div>
                  ) : null}

                  {excludeItems.length > 0 ? (
                    <div className="neighborhood-subsection">
                      <h4>{t.exclude} ({excludeItems.length})</h4>
                      <div className="neighborhood-card-grid">
                        {excludeItems.map(({ item, index }) => (
                          <div className="neighborhood-card" key={rowKey(item)}>
                            <span>{item.district}</span>
                            <button
                              type="button"
                              className="files-btn neighborhood-recover"
                              onClick={() => removePreference(index)}
                            >
                              {t.remove}
                            </button>
                          </div>
                        ))}
                      </div>
                    </div>
                  ) : null}
                </section>
              );
            })}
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
