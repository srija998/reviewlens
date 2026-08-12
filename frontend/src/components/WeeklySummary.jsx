// Bolds **marked** clauses from the LLM, plus any percentage figure it missed.
function formatHighlights(text) {
  if (!text) return text;
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, i) => {
    if (part.startsWith("**") && part.endsWith("**")) {
      return <strong key={i}>{part.slice(2, -2)}</strong>;
    }
    return part
      .split(/(\d+(?:\.\d+)?%)/g)
      .map((piece, j) => (/^\d+(?:\.\d+)?%$/.test(piece) ? <strong key={`${i}-${j}`}>{piece}</strong> : piece));
  });
}

export default function WeeklySummary({ summary, loading, error }) {
  if (loading) return <div className="empty-state">Generating summary...</div>;
  if (error) return <div className="empty-state">Could not generate a summary: {error}</div>;
  if (!summary) return <div className="empty-state">No summary available for this period yet.</div>;

  return (
    <div className="weekly-summary">
      <p className="weekly-summary__narrative">{formatHighlights(summary.narrative)}</p>
      <div className="weekly-summary__grid">
        <div>
          <div className="weekly-summary__heading">What went well</div>
          <p>{formatHighlights(summary.well_summary)}</p>
        </div>
        <div>
          <div className="weekly-summary__heading">Top pain point</div>
          {/* The parens are conditional: with no negative reviews in the period the model has no
              figure to quantify and returns an empty pain_point_metric, which would otherwise
              render as a bare "()". */}
          <p>
            {formatHighlights(summary.top_pain_point)}
            {summary.pain_point_metric?.trim() && (
              <span className="weekly-summary__metric"> ({formatHighlights(summary.pain_point_metric)})</span>
            )}
          </p>
        </div>
        <div>
          <div className="weekly-summary__heading">Recommendation</div>
          <p>{formatHighlights(summary.recommendation)}</p>
        </div>
      </div>
    </div>
  );
}
