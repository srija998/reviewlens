import { useState } from "react";
import { postChat } from "../api";
import ChatChart from "./ChatChart";

function ResultTable({ table }) {
  if (!table?.columns?.length) return null;
  if (!table.rows.length) return null;

  return (
    <div className="chat-widget__table-wrap">
      <table className="feedback-table">
        <thead>
          <tr>
            {table.columns.map((c) => (
              <th key={c}>{c.replace(/_/g, " ")}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {table.rows.map((row, i) => (
            <tr key={i}>
              {row.map((cell, j) => (
                <td key={j}>{cell === null ? "—" : String(cell)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function ChatWidget() {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    if (!question.trim()) return;
    const q = question;
    const history = messages.slice(-8).map((m) => ({ role: m.role, content: m.text, sql: m.sql }));
    setMessages((m) => [...m, { role: "user", text: q }]);
    setQuestion("");
    setLoading(true);
    try {
      const res = await postChat(q, history);
      setMessages((m) => [
        ...m,
        { role: "assistant", text: res.answer, sources: res.sources, table: res.table, sql: res.sql, chart: res.chart },
      ]);
    } catch (err) {
      setMessages((m) => [...m, { role: "assistant", text: `Error: ${err.message}` }]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="chat-widget">
      <div className="chat-widget__messages">
        {messages.length === 0 && (
          <div className="empty-state">
            Ask things like "show this week's critical issues", "how many negative reviews per category",
            or "list refund complaints with their urgency".
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`chat-widget__message chat-widget__message--${m.role}`}>
            <div>{m.text}</div>
            <ChatChart chart={m.chart} />
            <ResultTable table={m.table} />
            {m.sources?.length > 0 && (
              <ul className="chat-widget__sources">
                {m.sources.map((s) => (
                  <li key={s.feedback_id}>[{s.feedback_id}] {s.snippet}</li>
                ))}
              </ul>
            )}
            {m.sql && (
              <details className="chat-widget__sql">
                <summary>View query</summary>
                <pre>{m.sql}</pre>
              </details>
            )}
          </div>
        ))}
        {loading && <div className="chat-widget__message chat-widget__message--assistant">Thinking...</div>}
      </div>
      <form className="chat-widget__form" onSubmit={handleSubmit}>
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask a question about the feedback..."
        />
        <button type="submit" disabled={loading}>Send</button>
      </form>
    </div>
  );
}
