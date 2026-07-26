export default function MetricCard({ label, value, sublabel }) {
  return (
    <div className="metric-card">
      <div className="metric-card__value">{value}</div>
      <div className="metric-card__label">{label}</div>
      {sublabel && <div className="metric-card__sublabel">{sublabel}</div>}
    </div>
  );
}
