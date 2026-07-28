const BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

async function request(path, options) {
  const res = await fetch(`${BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`${res.status} ${res.statusText}: ${body}`);
  }
  return res.json();
}

export function getAggregates(period = "month", { date_from, date_to } = {}) {
  const params = new URLSearchParams({ period });
  if (date_from) params.set("date_from", date_from);
  if (date_to) params.set("date_to", date_to);
  return request(`/aggregates?${params.toString()}`);
}

export function getFeedback({ limit = 50, offset = 0, category, sentiment, date_from, date_to } = {}) {
  const params = new URLSearchParams({ limit, offset });
  if (category) params.set("category", category);
  if (sentiment) params.set("sentiment", sentiment);
  if (date_from) params.set("date_from", date_from);
  if (date_to) params.set("date_to", date_to);
  return request(`/feedback?${params.toString()}`);
}

export function getSummary(periodStart, periodType = "month", force = false) {
  const params = new URLSearchParams({ period_start: periodStart, period_type: periodType, force });
  return request(`/summary?${params.toString()}`);
}

export function postChat(question, filters = {}, history = []) {
  return request("/chat", { method: "POST", body: JSON.stringify({ question, history, ...filters }) });
}

export function postFeedback(reviewDescription, rating) {
  return request("/feedback", {
    method: "POST",
    body: JSON.stringify({
      review_date: new Date().toISOString(),
      review_description: reviewDescription,
      rating,
    }),
  });
}
