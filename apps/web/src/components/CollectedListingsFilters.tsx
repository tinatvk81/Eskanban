"use client";

import { useEffect, useState } from "react";
import { CityPicker } from "@/components/CityPicker";
import { JalaliDateField } from "@/components/JalaliDateField";
import type { Locale } from "@/i18n/config";
import type { Messages } from "@/i18n/messages/types";
import type { VocabMap } from "@/lib/propertyTypes";

type Props = {
  locale: Locale;
  messages: Messages["listings"]["collected"];
  vocab: VocabMap;
  source: string;
  sellerType: string;
  postedAfter: string;
  cityId: number | null;
  dealType: string;
  propertyType: string;
  district: string;
};

const SOURCES = ["sheypoor", "divar", "ihome", "kilid"] as const;

export function CollectedListingsFilters({
  locale,
  messages: c,
  vocab,
  source,
  sellerType,
  postedAfter,
  cityId,
  dealType,
  propertyType,
  district,
}: Props) {
  const [selectedCityId, setSelectedCityId] = useState<number | null>(cityId);
  const [selectedDistrict, setSelectedDistrict] = useState(district);
  const [districts, setDistricts] = useState<string[]>([]);
  const [districtsLoading, setDistrictsLoading] = useState(false);

  useEffect(() => {
    if (selectedCityId === null) {
      setDistricts([]);
      return;
    }
    const controller = new AbortController();
    setDistrictsLoading(true);
    fetch(`/api/listings/collected/districts?city_id=${selectedCityId}`, {
      signal: controller.signal,
      cache: "no-store",
    })
      .then(async (response) => {
        if (!response.ok) throw new Error("districts_unavailable");
        return (await response.json()) as string[];
      })
      .then((items) => setDistricts(items))
      .catch(() => { if (!controller.signal.aborted) setDistricts([]); })
      .finally(() => { if (!controller.signal.aborted) setDistrictsLoading(false); });
    return () => controller.abort();
  }, [selectedCityId]);

  const dealTypes = vocab.deal_types ?? [];
  const propertyTypes = vocab.property_types ?? [];

  return (
    <form method="get" action={`/${locale}/listings`} className="files-grid listings-filters-form">
      <input type="hidden" name="tab" value="collected" />
      <label className="files-field">
        <span>{c.filterLabel}</span>
        <select name="source" defaultValue={source}>
          <option value="">{c.allSources}</option>
          {SOURCES.map((item) => (
            <option key={item} value={item}>
              {c.sources[item]}
            </option>
          ))}
        </select>
      </label>

      <label className="files-field">
        <span>{c.sellerTypeLabel}</span>
        <select name="seller_type" defaultValue={sellerType}>
          <option value="">{c.allSellerTypes}</option>
          <option value="private_person">{c.privatePerson}</option>
          <option value="agency">{c.agency}</option>
          <option value="unknown">{c.unknownSeller}</option>
        </select>
      </label>

      <JalaliDateField
        locale={locale}
        name="posted_after"
        label={c.postedAfterLabel}
        value={postedAfter}
        placeholder={c.jalaliDatePlaceholder}
      />

      <div className="files-field">
        <CityPicker
          initialCityId={cityId}
          value={selectedCityId}
          onChange={(id) => { setSelectedCityId(id); setSelectedDistrict(""); }}
          label={c.cityLabel}
          placeholder={c.cityPlaceholder}
          searching={c.citySearching}
          noResults={c.cityNoResults}
          cityCodeLabel={c.cityCodeLabel}
          selectedCityIdLabel={c.selectedCityIdLabel}
        />
        <input
          type="hidden"
          name="city_id"
          value={selectedCityId ?? ""}
        />
      </div>

      <label className="files-field">
        <span>{c.districtLabel}</span>
        <select
          name="district"
          value={selectedDistrict}
          disabled={selectedCityId === null || districtsLoading}
          onChange={(event) => setSelectedDistrict(event.target.value)}
        >
          <option value="">{c.allDistricts}</option>
          <option value="__unknown__">{c.unknownDistrict}</option>
          {districts.map((item) => <option key={item} value={item}>{item}</option>)}
        </select>
        {districtsLoading ? <small>{c.districtLoading}</small> : null}
      </label>

      <label className="files-field">
        <span>{c.dealTypeLabel}</span>
        <select name="deal_type" defaultValue={dealType}>
          <option value="">{c.allDealTypes}</option>
          {dealTypes.map((item) => (
            <option key={item.key} value={item.key}>
              {item[locale]}
            </option>
          ))}
        </select>
      </label>

      <label className="files-field">
        <span>{c.propertyTypeLabel}</span>
        <select name="property_type" defaultValue={propertyType}>
          <option value="">{c.allPropertyTypes}</option>
          {propertyTypes.map((item) => (
            <option key={item.key} value={item.key}>
              {item[locale]}
            </option>
          ))}
        </select>
      </label>

      <div className="files-actions">
        <button type="submit" className="files-btn files-btn--primary">
          {c.applyFilter}
        </button>
        <a className="files-btn" href={`/${locale}/listings?tab=collected`}>
          {c.clearFilters}
        </a>
      </div>
    </form>
  );
}
