import { BarElement, CategoryScale, Chart as ChartJS, LinearScale, Tooltip } from "chart.js";
import { Bar } from "react-chartjs-2";

ChartJS.register(CategoryScale, LinearScale, BarElement, Tooltip);

export default function ChatChart({ chart }) {
  if (!chart?.labels?.length) return null;

  const data = {
    labels: chart.labels,
    datasets: [
      {
        label: chart.y_label,
        data: chart.values,
        backgroundColor: "#4f7cff",
        borderRadius: 4,
      },
    ],
  };

  const options = {
    plugins: { legend: { display: false } },
    scales: {
      x: { title: { display: true, text: chart.x_label } },
      y: { beginAtZero: true, ticks: { precision: 0 }, title: { display: true, text: chart.y_label } },
    },
  };

  return (
    <div className="chat-widget__chart">
      <Bar data={data} options={options} />
      {chart.truncated && (
        <div className="chat-widget__chart-note">Showing the first {chart.labels.length} results.</div>
      )}
    </div>
  );
}
