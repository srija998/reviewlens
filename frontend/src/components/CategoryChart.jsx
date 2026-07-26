import { BarElement, CategoryScale, Chart as ChartJS, LinearScale, Tooltip } from "chart.js";
import { Bar } from "react-chartjs-2";

ChartJS.register(CategoryScale, LinearScale, BarElement, Tooltip);

const COLORS = [
  "#4f7cff", "#22c55e", "#f59e0b", "#ef4444", "#a855f7",
  "#06b6d4", "#84cc16", "#ec4899", "#64748b", "#0ea5e9",
];

export default function CategoryChart({ categoryCounts }) {
  const entries = Object.entries(categoryCounts || {}).sort((a, b) => b[1] - a[1]);
  if (entries.length === 0) {
    return <div className="empty-state">No categorized feedback for this period yet.</div>;
  }

  const data = {
    labels: entries.map(([label]) => label),
    datasets: [
      {
        data: entries.map(([, count]) => count),
        backgroundColor: entries.map((_, i) => COLORS[i % COLORS.length]),
        borderRadius: 4,
      },
    ],
  };

  const options = {
    indexAxis: "y",
    plugins: { legend: { display: false } },
    scales: { x: { beginAtZero: true, ticks: { precision: 0 } } },
  };

  return (
    <div className="chart-wrap">
      <Bar data={data} options={options} />
    </div>
  );
}
