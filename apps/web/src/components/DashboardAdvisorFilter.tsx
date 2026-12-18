"use client";

import type { AdvisorOption } from "@/components/PropertyActions";

type Props = {
  action: string; // "/{locale}/dashboard"
  label: string;
  allLabel: string;
  value: string; // selected advisor id, "" = all
  advisors: AdvisorOption[];
};

/** Manager-only advisor filter on the dashboard table; submits itself on change. */
export function DashboardAdvisorFilter({ action, label, allLabel, value, advisors }: Props) {
  return (
    <form action={action} method="get" className="dash-advisor-filter">
      <label className="dash-sr" htmlFor="dash-advisor">
        {label}
      </label>
      <select
        id="dash-advisor"
        name="advisor"
        defaultValue={value}
        onChange={(event) => event.currentTarget.form?.requestSubmit()}
      >
        <option value="">{allLabel}</option>
        {advisors.map((advisor) => (
          <option key={advisor.id} value={advisor.id}>
            {advisor.full_name}
          </option>
        ))}
      </select>
    </form>
  );
}
