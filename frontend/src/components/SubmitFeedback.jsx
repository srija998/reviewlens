import { useState } from "react";
import { postFeedback } from "../api";

// onSubmitted is called after a successful submit, so App.jsx can
// refresh the dashboard numbers (total feedback count, etc).
export default function SubmitFeedback({ onSubmitted }) {
  const [reviewText, setReviewText] = useState("");
  const [rating, setRating] = useState(5);
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  function handleSubmit(e) {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    postFeedback(reviewText, Number(rating))
      .then((data) => {
        setResult(data);
        onSubmitted?.();
      })
      .catch((err) => setError(err.message))
      .finally(() => setSubmitting(false));
  }

  function handleSubmitAnother() {
    setResult(null);
    setReviewText("");
    setRating(5);
  }

  if (result) {
    return (
      <div className="submit-feedback">
        <h2>Thank you!</h2>
        <p>Your feedback has been submitted.</p>
        <button className="submit-feedback__again" onClick={handleSubmitAnother}>
          Submit another response
        </button>
      </div>
    );
  }

  return (
    <form className="submit-feedback" onSubmit={handleSubmit}>
      <h2>Share your feedback</h2>

      <label>
        Rating
        <select value={rating} onChange={(e) => setRating(e.target.value)}>
          <option value={5}>5 - Excellent</option>
          <option value={4}>4 - Good</option>
          <option value={3}>3 - Okay</option>
          <option value={2}>2 - Poor</option>
          <option value={1}>1 - Terrible</option>
        </select>
      </label>

      <label>
        Your feedback
        <textarea
          value={reviewText}
          onChange={(e) => setReviewText(e.target.value)}
          rows={5}
          required
        />
      </label>

      {error && <p className="submit-feedback__error">{error}</p>}

      <button type="submit" disabled={submitting || !reviewText.trim()}>
        {submitting ? "Submitting..." : "Submit Feedback"}
      </button>
    </form>
  );
}
