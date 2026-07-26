import { ArcElement, Chart as ChartJS, Legend, Tooltip } from "chart.js";
import { Doughnut } from "react-chartjs-2";

ChartJS.register(ArcElement, Tooltip, Legend);

const SERIES_COLORS = { positive: "#22c55e", neutral: "#f59e0b", negative: "#ef4444" };
const SENTIMENTS = ["positive", "neutral", "negative"];

export default function SentimentChart({ sentimentPct, sentimentCounts }) {
  const entries = SENTIMENTS.filter((s) => sentimentPct?.[s] != null);
  if (entries.length === 0) {
    return <div className="empty-state">No sentiment data yet.</div>;
  }

  const capitalize = (s) => s.charAt(0).toUpperCase() + s.slice(1);

  const data = {
    labels: entries.map(capitalize),
    datasets: [
      {
        data: entries.map((s) => sentimentPct[s]),
        backgroundColor: entries.map((s) => SERIES_COLORS[s]),
      },
    ],
  };

  const options = {
    plugins: {
      tooltip: {
        callbacks: {
          label: (ctx) => {
            const s = entries[ctx.dataIndex];
            const count = sentimentCounts?.[s];
            return count != null ? `${ctx.label}: ${sentimentPct[s]}% (${count})` : `${ctx.label}: ${sentimentPct[s]}%`;
          },
        },
      },
    },
  };

  return (
    <div className="chart-wrap">
      <Doughnut data={data} options={options} />
    </div>
  );
}
