import { BarElement, CategoryScale, Chart as ChartJS, LinearScale, Tooltip } from "chart.js";
import { Bar } from "react-chartjs-2";

import { combineCategoryCounts } from "../categoryUtils";

ChartJS.register(CategoryScale, LinearScale, BarElement, Tooltip);

const COLORS = [
  "#4f7cff", "#22c55e", "#f59e0b", "#ef4444", "#a855f7",
  "#06b6d4", "#84cc16", "#ec4899", "#64748b", "#0ea5e9",
];

export default function CategoryChart({ categoryCounts, secondaryCategoryCounts }) {
  const primary = categoryCounts || {};
  const secondary = secondaryCategoryCounts || {};

  // One bar per category, counting a review under every topic it raises. The tooltip splits the
  // bar back into primary vs secondary so a tall bar can't be misread as "all of these reviews
  // are mainly about this".
  const combined = combineCategoryCounts(primary, secondary);
  const entries = Object.entries(combined).sort((a, b) => b[1] - a[1]);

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
    plugins: {
      legend: { display: false },
      tooltip: {
        callbacks: {
          label: (ctx) => {
            const category = ctx.label;
            const primaryCount = primary[category] || 0;
            const secondaryCount = secondary[category] || 0;
            const parts = [`${primaryCount} primary`];
            if (secondaryCount > 0) parts.push(`${secondaryCount} secondary`);
            return `${ctx.parsed.x} mentions (${parts.join(", ")})`;
          },
        },
      },
    },
    scales: {
      x: {
        beginAtZero: true,
        ticks: { precision: 0 },
        title: { display: true, text: "mentions (primary + secondary)" },
      },
    },
  };

  return (
    <div className="chart-wrap">
      <Bar data={data} options={options} />
    </div>
  );
}
