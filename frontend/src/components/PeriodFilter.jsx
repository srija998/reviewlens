import { periodMonth, periodYear } from "../dateUtils";

const PERIOD_TYPES = [
  { value: "all", label: "All time" },
  { value: "day", label: "Daily" },
  { value: "week", label: "Weekly" },
  { value: "month", label: "Monthly" },
  { value: "year", label: "Yearly" },
];

const MONTH_NAMES = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];

export default function PeriodFilter({
  periodType,
  onPeriodTypeChange,
  years,
  months,
  weeks,
  days,
  filterYear,
  onYearChange,
  filterMonth,
  onMonthChange,
  filterWeek,
  onWeekChange,
  filterDay,
  onDayChange,
  customFrom,
  customTo,
  onCustomFromChange,
  onCustomToChange,
}) {
  return (
    <div className="period-picker">
      <select value={periodType} onChange={(e) => onPeriodTypeChange(e.target.value)}>
        {periodType === "custom" && <option value="custom" disabled>Custom range</option>}
        {PERIOD_TYPES.map((p) => (
          <option key={p.value} value={p.value}>{p.label}</option>
        ))}
      </select>

      {periodType !== "all" && (
        <select value={filterYear ?? ""} onChange={(e) => onYearChange(Number(e.target.value))}>
          <option value="" disabled>Year</option>
          {years.map((y) => {
            const year = periodYear(y.period_start);
            return (
              <option key={year} value={year}>
                {year} ({y.total_count})
              </option>
            );
          })}
        </select>
      )}

      {(periodType === "month" || periodType === "day") && filterYear && (
        <select value={filterMonth ?? ""} onChange={(e) => onMonthChange(Number(e.target.value))}>
          <option value="" disabled>Month</option>
          {months.map((m) => {
            const month = periodMonth(m.period_start);
            return (
              <option key={month} value={month}>
                {MONTH_NAMES[month - 1]} ({m.total_count})
              </option>
            );
          })}
        </select>
      )}

      {periodType === "day" && filterMonth && (
        <select value={filterDay ?? ""} onChange={(e) => onDayChange(e.target.value)}>
          <option value="" disabled>Date</option>
          {days.map((d) => (
            <option key={d.period_start} value={d.period_start}>
              {new Date(d.period_start).toLocaleDateString(undefined, { month: "short", day: "numeric" })} ({d.total_count})
            </option>
          ))}
        </select>
      )}

      {periodType === "week" && filterYear && (
        <select value={filterWeek ?? ""} onChange={(e) => onWeekChange(e.target.value)}>
          <option value="" disabled>Week</option>
          {weeks.map((w) => (
            <option key={w.period_start} value={w.period_start}>
              Week of {new Date(w.period_start).toLocaleDateString(undefined, { month: "long", day: "numeric" })} ({w.total_count})
            </option>
          ))}
        </select>
      )}

      <div className="period-picker__custom-range">
        <input
          type="date"
          aria-label="From date"
          value={customFrom}
          onChange={(e) => onCustomFromChange(e.target.value)}
        />
        <span className="period-picker__custom-range-sep">to</span>
        <input
          type="date"
          aria-label="To date"
          value={customTo}
          onChange={(e) => onCustomToChange(e.target.value)}
        />
      </div>
    </div>
  );
}
