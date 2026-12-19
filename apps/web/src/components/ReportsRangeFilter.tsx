"use client";

type Option = { value: number; label: string };

type Props = {
  action: string;
  label: string;
  value: number;
  options: Option[];
};

/** Self-submitting date-range filter for the reports page timeline. */
export function ReportsRangeFilter({ action, label, value, options }: Props) {
  return (
    <form action={action} method="get" className="dash-advisor-filter">
      <label className="dash-sr" htmlFor="reports-range">
        {label}
      </label>
      <select
        id="reports-range"
        name="days"
        defaultValue={value}
        onChange={(event) => event.currentTarget.form?.requestSubmit()}
      >
        {options.map((opt) => (
          <option key={opt.value} value={opt.value}>
            {opt.label}
          </option>
        ))}
      </select>
    </form>
  );
}