import { useEffect, useState } from "react";
import { getFeedback } from "../api";

const PAGE_SIZE = 10;

export default function FeedbackTable({ categories, dateFrom, dateTo }) {
  const [rows, setRows] = useState([]);
  const [page, setPage] = useState(0);
  const [category, setCategory] = useState("");
  const [sentiment, setSentiment] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    setPage(0);
  }, [dateFrom, dateTo]);

  useEffect(() => {
    setLoading(true);
    setError(null);
    getFeedback({
      limit: PAGE_SIZE,
      offset: page * PAGE_SIZE,
      category: category || undefined,
      sentiment: sentiment || undefined,
      date_from: dateFrom,
      date_to: dateTo,
    })
      .then(setRows)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [page, category, sentiment, dateFrom, dateTo]);

  return (
    <div>
      <div className="feedback-table__filters">
        <select value={category} onChange={(e) => { setCategory(e.target.value); setPage(0); }}>
          <option value="">All categories</option>
          {(categories || []).map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>
        <select value={sentiment} onChange={(e) => { setSentiment(e.target.value); setPage(0); }}>
          <option value="">All sentiments</option>
          <option value="positive">positive</option>
          <option value="neutral">neutral</option>
          <option value="negative">negative</option>
        </select>
      </div>

      {error && <div className="empty-state">Error loading feedback: {error}</div>}
      {!error && loading && <div className="empty-state">Loading...</div>}
      {!error && !loading && rows.length === 0 && <div className="empty-state">No feedback matches these filters.</div>}

      {!error && !loading && rows.length > 0 && (
        <table className="feedback-table">
          <thead>
            <tr>
              <th>Date</th>
              <th>Review</th>
              <th>Rating</th>
              <th>Category</th>
              <th>Sentiment</th>
              <th>Urgency</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id} className={r.classification?.needs_review ? "row--needs-review" : ""}>
                <td>{new Date(r.review_date).toLocaleDateString()}</td>
                <td className="feedback-table__text">{r.review_description}</td>
                <td>{r.rating}</td>
                <td>{r.classification?.primary_category ?? "—"}</td>
                <td className={`sentiment-badge sentiment-badge--${r.classification?.sentiment ?? "none"}`}>
                  {r.classification?.sentiment ?? "—"}
                </td>
                <td>{r.classification?.urgency ?? "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <div className="feedback-table__pagination">
        <button disabled={page === 0} onClick={() => setPage((p) => p - 1)}>Prev</button>
        <span>Page {page + 1}</span>
        <button disabled={rows.length < PAGE_SIZE} onClick={() => setPage((p) => p + 1)}>Next</button>
      </div>
    </div>
  );
}
