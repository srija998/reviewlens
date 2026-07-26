import { useEffect, useMemo, useState } from "react";
import "./App.css";
import { getAggregates, getSummary } from "./api";
import CategoryChart from "./components/CategoryChart";
import ChatWidget from "./components/ChatWidget";
import FeedbackTable from "./components/FeedbackTable";
import MetricCard from "./components/MetricCard";
import SentimentChart from "./components/SentimentChart";
import ThemeList from "./components/ThemeList";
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

  // Pulled out into its own function (instead of only living inside
  // useEffect) so we can call it again after a customer submits feedback,
  // and the dashboard numbers pick up the new submission.
  function loadAggregates() {
    getAggregates("month")
      .then(setAggregates)
      .catch((err) => setAggError(err.message));

    getAggregates("week")
      .then((data) => {
        const periods = data.periods || [];
        setWeekPeriods(periods);
        if (periods.length) setSelectedWeek(periods[periods.length - 1].period_start);
      })
      .catch((err) => setAggError(err.message));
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
  }, [selectedWeek]);

  const categories = useMemo(() => Object.keys(aggregates?.overall_category_counts || {}), [aggregates]);
  const topCategory = useMemo(() => {
    const entries = Object.entries(aggregates?.overall_category_counts || {});
    if (!entries.length) return "—";
    return entries.sort((a, b) => b[1] - a[1])[0][0];
  }, [aggregates]);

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
            <h1>PulseAi</h1>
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
    return <div className="app app--error">Could not load dashboard: {aggError}. Is the backend running on :8000?</div>;
  }

  return (
    <div className="app">
      <header className="app__header">
        <div className="app__header-row">
          <h1>PulseAi</h1>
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
                  <CategoryChart categoryCounts={aggregates?.overall_category_counts} />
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
                <h2>Top Themes</h2>
                <ThemeList topThemes={aggregates?.overall_top_themes} />
              </section>

              <section className="panel">
                <h2>Feedback</h2>
                <FeedbackTable categories={categories} />
              </section>
            </>
          )}

          {cxPage === "weekly" && (
            <section className="panel">
              <div className="panel__header-row">
                <h2>Weekly insight summary</h2>
                <select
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
              <h2>Ask PulseAi</h2>
              <ChatWidget />
            </section>
          )}
        </>
      )}
    </div>
  );
}
