export default function WeeklySummary({ summary, loading, error }) {
  if (loading) return <div className="empty-state">Generating summary...</div>;
  if (error) return <div className="empty-state">Could not generate a summary: {error}</div>;
  if (!summary) return <div className="empty-state">No summary available for this period yet.</div>;

  return (
    <div className="weekly-summary">
      <p className="weekly-summary__narrative">{summary.narrative}</p>
      <div className="weekly-summary__grid">
        <div>
          <div className="weekly-summary__heading">What went well</div>
          <p>{summary.well_summary}</p>
        </div>
        <div>
          <div className="weekly-summary__heading">Top pain point</div>
          <p>{summary.top_pain_point} <span className="weekly-summary__metric">({summary.pain_point_metric})</span></p>
        </div>
        <div>
          <div className="weekly-summary__heading">Recommendation</div>
          <p>{summary.recommendation}</p>
        </div>
      </div>
    </div>
  );
}
