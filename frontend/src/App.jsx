import { useEffect, useMemo, useState } from "react";
import "./App.css";
import { getAggregates, getSummary } from "./api";
import { combineCategoryCounts } from "./categoryUtils";
import { dayRange, monthRange, periodMonth, weekRange, yearRange } from "./dateUtils";
import CategoryChart from "./components/CategoryChart";
import ChatWidget from "./components/ChatWidget";
import FeedbackTable from "./components/FeedbackTable";
import MetricCard from "./components/MetricCard";
import PeriodFilter from "./components/PeriodFilter";
import SentimentChart from "./components/SentimentChart";
import ThemeList from "./components/ThemeList";
import WeeklyComparisonChart from "./components/WeeklyComparisonChart";
import WeeklySummary from "./components/WeeklySummary";
import RoleSelect from "./components/RoleSelect";
import SubmitFeedback from "./components/SubmitFeedback";

export default function App() {
  const [role, setRole] = useState(null);
  const [aggregates, setAggregates] = useState(null);
  const [aggError, setAggError] = useState(null);
  const [weekPeriods, setWeekPeriods] = useState([]);
  const [selectedWeek, setSelectedWeek] = useState(null);
  const [weekSummary, setWeekSummary] = useState(null);
  const [weekSummaryLoading, setWeekSummaryLoading] = useState(false);
  const [weekSummaryError, setWeekSummaryError] = useState(null);
  const [cxPage, setCxPage] = useState("dashboard");

  // Bumped on every successful submit. The filter-reset below sets state that is usually already
  // at its default ("all", no year/month), and React skips a re-render when the value is
  // unchanged -- so the dashboard fetch never re-ran and the new review only appeared on a manual
  // page reload. This counter always changes, so it is the dependency that actually refetches.
  const [refreshKey, setRefreshKey] = useState(0);

  // Dashboard drill-down filter: all | day | week | month | year.
  const [periodType, setPeriodType] = useState("all");
  const [years, setYears] = useState([]);
  const [months, setMonths] = useState([]);
  const [weeks, setWeeks] = useState([]);
  const [days, setDays] = useState([]);
  const [filterYear, setFilterYear] = useState(null);
  const [filterMonth, setFilterMonth] = useState(null);
  const [filterWeek, setFilterWeek] = useState(null);
  const [filterDay, setFilterDay] = useState(null);
  const [customFrom, setCustomFrom] = useState("");
  const [customTo, setCustomTo] = useState("");

  // Pulled out into its own function (instead of only living inside
  // useEffect) so we can call it again after a customer submits feedback,
  // and the dashboard numbers pick up the new submission.
  function loadAggregates() {
    getAggregates("week")
      .then((data) => {
        const periods = data.periods || [];
        setWeekPeriods(periods);
        if (periods.length) setSelectedWeek(periods[periods.length - 1].period_start);
      })
      .catch((err) => setAggError(err.message));

    getAggregates("year")
      .then((data) => setYears(data.periods || []))
      .catch((err) => setAggError(err.message));

    setPeriodType("all");
    setFilterYear(null);
    setFilterMonth(null);
    setFilterWeek(null);
    setFilterDay(null);
    setCustomFrom("");
    setCustomTo("");
    setRefreshKey((k) => k + 1);
  }

  useEffect(() => {
    loadAggregates();
  }, []);

  useEffect(() => {
    if (!selectedWeek) return;
    setWeekSummaryLoading(true);
    setWeekSummaryError(null);
    getSummary(selectedWeek, "week")
      .then(setWeekSummary)
      .catch((err) => setWeekSummaryError(err.message))
      .finally(() => setWeekSummaryLoading(false));
    // refreshKey is a dependency so that submitting feedback for the week already on screen
    // re-fetches the summary. Without it, loadAggregates() sets selectedWeek to the same
    // value, React bails out, and the panel keeps rendering the pre-submit narrative.
  }, [selectedWeek, refreshKey]);

  function handlePeriodTypeChange(next) {
    setPeriodType(next);
    setFilterYear(null);
    setFilterMonth(null);
    setFilterWeek(null);
    setFilterDay(null);
    setCustomFrom("");
    setCustomTo("");
  }

  // Picking a custom date replaces the preset drill-down, so clear it.
  // periodType becomes "custom" (not "all") so that clicking "All time"
  // afterwards is a real change and actually resets the dashboard.
  function handleCustomFromChange(value) {
    setCustomFrom(value);
    setPeriodType("custom");
    setFilterYear(null);
    setFilterMonth(null);
    setFilterWeek(null);
    setFilterDay(null);
  }

  function handleCustomToChange(value) {
    setCustomTo(value);
    setPeriodType("custom");
    setFilterYear(null);
    setFilterMonth(null);
    setFilterWeek(null);
    setFilterDay(null);
  }

  function handleYearChange(year) {
    setFilterYear(year);
    setFilterMonth(null);
    setFilterWeek(null);
    setFilterDay(null);
  }

  function handleMonthChange(month) {
    setFilterMonth(month);
    setFilterDay(null);
  }

  // Populate the Month/Week dropdowns once a year is chosen.
  useEffect(() => {
    if (!filterYear) {
      setMonths([]);
      setWeeks([]);
      return;
    }
    const range = yearRange(filterYear);
    if (periodType === "month" || periodType === "day") {
      getAggregates("month", range)
        .then((data) => setMonths(data.periods || []))
        .catch((err) => setAggError(err.message));
    }
    if (periodType === "week") {
      getAggregates("week", range)
        .then((data) => setWeeks(data.periods || []))
        .catch((err) => setAggError(err.message));
    }
  }, [filterYear, periodType]);

  // Populate the Date dropdown once a year + month are chosen (Daily mode).
  useEffect(() => {
    if (periodType !== "day" || !filterYear || !filterMonth) {
      setDays([]);
      return;
    }
    getAggregates("day", monthRange(filterYear, filterMonth))
      .then((data) => setDays(data.periods || []))
      .catch((err) => setAggError(err.message));
  }, [filterYear, filterMonth, periodType]);

  // Default each dropdown to its most recent option once loaded, mirroring
  // the existing week-picker default-to-latest behaviour.
  useEffect(() => {
    if (periodType !== "all" && !filterYear && years.length) {
      setFilterYear(new Date(years[years.length - 1].period_start).getFullYear());
    }
  }, [periodType, years, filterYear]);

  useEffect(() => {
    if ((periodType === "month" || periodType === "day") && filterYear && !filterMonth && months.length) {
      setFilterMonth(periodMonth(months[months.length - 1].period_start));
    }
  }, [periodType, filterYear, filterMonth, months]);

  useEffect(() => {
    if (periodType === "week" && filterYear && !filterWeek && weeks.length) {
      setFilterWeek(weeks[weeks.length - 1].period_start);
    }
  }, [periodType, filterYear, filterWeek, weeks]);

  useEffect(() => {
    if (periodType === "day" && filterYear && filterMonth && !filterDay && days.length) {
      setFilterDay(days[days.length - 1].period_start);
    }
  }, [periodType, filterYear, filterMonth, filterDay, days]);

  const hasCustomRange = !!customFrom && !!customTo;

  const filterComplete =
    hasCustomRange ||
    periodType === "all" ||
    (periodType === "year" && !!filterYear) ||
    (periodType === "month" && !!filterYear && !!filterMonth) ||
    (periodType === "week" && !!filterWeek) ||
    (periodType === "day" && !!filterYear && !!filterMonth && !!filterDay);

  const dashboardRange = useMemo(() => {
    if (hasCustomRange) return { date_from: `${customFrom}T00:00:00`, date_to: `${customTo}T23:59:59` };
    if (periodType === "year" && filterYear) return yearRange(filterYear);
    if (periodType === "month" && filterYear && filterMonth) return monthRange(filterYear, filterMonth);
    if (periodType === "week" && filterWeek) return weekRange(filterWeek);
    if (periodType === "day" && filterDay) return dayRange(filterDay);
    return {};
  }, [hasCustomRange, customFrom, customTo, periodType, filterYear, filterMonth, filterWeek, filterDay]);

  // Fetches the dashboard's displayed analytics whenever the drill-down
  // filter changes (including "all", which fetches the unfiltered dataset).
  useEffect(() => {
    if (!filterComplete) return;
    const period = hasCustomRange || periodType === "all" ? "month" : periodType;
    getAggregates(period, dashboardRange)
      .then(setAggregates)
      .catch((err) => setAggError(err.message));
  }, [periodType, dashboardRange, filterComplete, hasCustomRange, refreshKey]);

  // Counted the same way the category chart counts, so the card and the chart can't disagree:
  // a review counts under every topic it raises, not just its primary one.
  const categoryMentions = useMemo(
    () =>
      combineCategoryCounts(
        aggregates?.overall_category_counts,
        aggregates?.overall_secondary_category_counts,
      ),
    [aggregates],
  );

  const categories = useMemo(() => Object.keys(categoryMentions), [categoryMentions]);
  const topCategory = useMemo(() => {
    const entries = Object.entries(categoryMentions);
    if (!entries.length) return "—";
    return entries.sort((a, b) => b[1] - a[1])[0][0];
  }, [categoryMentions]);

  const totalFeedback = useMemo(
    () => (aggregates?.periods || []).reduce((sum, p) => sum + p.total_count, 0),
    [aggregates],
  );

  const divergence = aggregates?.sentiment_rating_divergence;

  if (!role) {
    return <RoleSelect onSelectRole={setRole} />;
  }

  if (role === "customer") {
    return (
      <div className="app">
        <header className="app__header">
          <div className="app__header-row">
            <h1>ReviewLens</h1>
            <button className="home-button" onClick={() => setRole(null)}>
              ← Home
            </button>
          </div>
        </header>
        <SubmitFeedback onSubmitted={loadAggregates} />
      </div>
    );
  }

  if (aggError) {
    return <div className="app app--error">Could not load dashboard: {aggError}. Is the backend running on :8001?</div>;
  }

  return (
    <div className="app">
      <header className="app__header">
        <div className="app__header-row">
          <h1>ReviewLens</h1>
          <button className="home-button" onClick={() => setRole(null)}>
            ← Home
          </button>
        </div>
        <p>AI-powered feedback categorisation, sentiment, themes, and weekly insight summaries.</p>
      </header>

      <nav className="cx-nav">
        <button
          className={cxPage === "dashboard" ? "cx-nav__button cx-nav__button--active" : "cx-nav__button"}
          onClick={() => setCxPage("dashboard")}
        >
          Dashboard
        </button>
        <button
          className={cxPage === "weekly" ? "cx-nav__button cx-nav__button--active" : "cx-nav__button"}
          onClick={() => setCxPage("weekly")}
        >
          Weekly Reports
        </button>
        <button
          className={cxPage === "ask" ? "cx-nav__button cx-nav__button--active" : "cx-nav__button"}
          onClick={() => setCxPage("ask")}
        >
          Ask AI
        </button>
      </nav>

      {!aggregates ? (
        <div className="empty-state">Loading dashboard...</div>
      ) : (
        <>
          {cxPage === "dashboard" && (
            <>
              <PeriodFilter
                periodType={periodType}
                onPeriodTypeChange={handlePeriodTypeChange}
                years={years}
                months={months}
                weeks={weeks}
                days={days}
                filterYear={filterYear}
                onYearChange={handleYearChange}
                filterMonth={filterMonth}
                onMonthChange={handleMonthChange}
                filterWeek={filterWeek}
                onWeekChange={setFilterWeek}
                filterDay={filterDay}
                onDayChange={setFilterDay}
                customFrom={customFrom}
                customTo={customTo}
                onCustomFromChange={handleCustomFromChange}
                onCustomToChange={handleCustomToChange}
              />

              {!filterComplete ? (
                <div className="empty-state">
                  {periodType === "custom"
                    ? "Pick both a from and to date to view analytics for that range."
                    : `Choose a ${periodType} to view its analytics.`}
                </div>
              ) : (
                <>
                  <section className="metrics-row">
                    <MetricCard label="Total feedback" value={totalFeedback} />
                    <MetricCard label="Top category" value={topCategory} />
                    <MetricCard
                      label="Avg rating (overall)"
                      value={aggregates?.overall_avg_rating ?? "—"}
                    />
                    <MetricCard
                      label="Sentiment / rating agreement"
                      value={divergence?.agreement_rate != null ? `${Math.round(divergence.agreement_rate * 100)}%` : "—"}
                    />
                  </section>

                  <section className="grid-2">
                    <div className="panel">
                      <h2>Category Distribution</h2>
                      <CategoryChart
                        categoryCounts={aggregates?.overall_category_counts}
                        secondaryCategoryCounts={aggregates?.overall_secondary_category_counts}
                      />
                    </div>
                    <div className="panel">
                      <h2>Sentiment Trend</h2>
                      <SentimentChart
                        sentimentPct={aggregates?.overall_sentiment_pct}
                        sentimentCounts={aggregates?.overall_sentiment_counts}
                      />
                    </div>
                  </section>

                  <section className="panel">
                    <h2>Week over Week</h2>
                    <WeeklyComparisonChart weekPeriods={weekPeriods} />
                  </section>

                  <section className="panel">
                    <h2>Top Themes</h2>
                    <ThemeList topThemes={aggregates?.overall_top_themes} />
                  </section>

                  <section className="panel">
                    <h2>Feedback</h2>
                    <FeedbackTable categories={categories} dateFrom={dashboardRange.date_from} dateTo={dashboardRange.date_to} refreshKey={refreshKey} />
                  </section>
                </>
              )}
            </>
          )}

          {cxPage === "weekly" && (
            <section className="panel">
              <h2>Weekly insight summary</h2>
              <div className="week-picker-row">
                <select
                  id="week-select"
                  className="week-picker"
                  value={selectedWeek || ""}
                  onChange={(e) => setSelectedWeek(e.target.value)}
                >
                  {weekPeriods.map((p) => (
                    <option key={p.period_start} value={p.period_start}>
                      Week of {new Date(p.period_start).toLocaleDateString(undefined, { month: "long", day: "numeric" })}
                      {" "}({p.total_count} reviews)
                    </option>
                  ))}
                </select>
              </div>
              <WeeklySummary summary={weekSummary} loading={weekSummaryLoading} error={weekSummaryError} />
            </section>
          )}

          {cxPage === "ask" && (
            <section className="panel">
              <h2>Ask ReviewLens</h2>
              <ChatWidget />
            </section>
          )}
        </>
      )}
    </div>
  );
}