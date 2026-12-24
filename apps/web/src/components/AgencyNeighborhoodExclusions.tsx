"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { CityPicker } from "@/components/CityPicker";
import { DistrictMultiPicker } from "@/components/DistrictMultiPicker";
import type { Messages } from "@/i18n/messages/types";
import { fetchAllCollectedDistricts } from "@/lib/collectedDistricts";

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

function rowKey(item: Pick<Exclusion, "city_id" | "district">) {
  return `${item.city_id}::${normalizeDistrict(item.district)}`;
}

export function AgencyNeighborhoodExclusions({ messages: t }: Props) {
  const [items, setItems] = useState<Exclusion[]>([]);
  const [selectedCityId, setSelectedCityId] = useState<number | null>(null);
  const [selectedCityName, setSelectedCityName] = useState("");
  const [districts, setDistricts] = useState<string[]>([]);
  const [pickerKey, setPickerKey] = useState(0);

  const [loading, setLoading] = useState(true);
  const [districtsLoading, setDistrictsLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [loadError, setLoadError] = useState(false);
  const [saveError, setSaveError] = useState(false);
  const [saved, setSaved] = useState(false);
  const [notice, setNotice] = useState("");
  const hadItemsRef = useRef(false);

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
        const loaded = Array.isArray(payload.items) ? payload.items : [];
        setItems(loaded);
        if (loaded.length > 0) hadItemsRef.current = true;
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
      setSelectedCityName("");
      return;
    }

    const cityId: number = selectedCityId;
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
          const city = (await cityResponse.json()) as City;
          if (!controller.signal.aborted) setSelectedCityName(city.name);
        }

        if (!controller.signal.aborted) {
          setDistricts(districtOptions);
        }
      } catch {
        if (!controller.signal.aborted) {
          setDistricts([]);
        }
      } finally {
        if (!controller.signal.aborted) {
          setDistrictsLoading(false);
        }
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

  function addExclusion(district: string) {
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
      },
    ]);
  }

  function removeExclusion(index: number) {
    setItems((previous) => previous.filter((_, itemIndex) => itemIndex !== index));
    setSaved(false);
    setNotice("");
  }

  function clearCity() {
    setSelectedCityId(null);
    setSelectedCityName("");
    setDistricts([]);
    setPickerKey((previous) => previous + 1);
  }

  async function saveExclusions() {
    if (items.length === 0 && hadItemsRef.current) {
      const ok = window.confirm(
        "لیست محدودیت‌های آژانس خالی است اما قبلاً موردی داشت. ذخیره می‌شود و همه حذف می‌شوند؟",
      );
      if (!ok) return;
    }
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
              onPick={addExclusion}
              showModeToggle={false}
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

      <section className="neighborhood-panel" aria-labelledby="agency-exclusions-list-title">
        <div className="neighborhood-list-heading">
          <h2 id="agency-exclusions-list-title">محله‌های حذف‌شده</h2>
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
                <div className="neighborhood-card-grid">
                  {group.items.map(({ item, index }) => (
                    <div className="neighborhood-card" key={rowKey(item)}>
                      <span>{item.district}</span>
                      <button
                        type="button"
                        className="files-btn neighborhood-recover"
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
