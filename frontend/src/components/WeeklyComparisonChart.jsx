import { BarElement, CategoryScale, Chart as ChartJS, LinearScale, Tooltip } from "chart.js";
import { Bar } from "react-chartjs-2";

ChartJS.register(CategoryScale, LinearScale, BarElement, Tooltip);

export default function WeeklyComparisonChart({ weekPeriods }) {
  const periods = weekPeriods || [];
  if (periods.length === 0) {
    return <div className="empty-state">No weekly data yet.</div>;
  }

  const data = {
    labels: periods.map((p) => new Date(p.period_start).toLocaleDateString(undefined, { month: "short", day: "numeric" })),
    datasets: [
      {
        data: periods.map((p) => p.total_count),
        backgroundColor: "#4f7cff",
        borderRadius: 4,
      },
    ],
  };

  const options = {
    plugins: { legend: { display: false } },
    scales: { y: { beginAtZero: true, ticks: { precision: 0 } } },
  };

  return (
    <div className="chart-wrap">
      <Bar data={data} options={options} />
    </div>
  );
}
