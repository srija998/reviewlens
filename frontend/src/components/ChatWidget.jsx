import { useState } from "react";
import { postChat } from "../api";

export default function ChatWidget() {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    if (!question.trim()) return;
    const q = question;
    const history = messages.slice(-8).map((m) => ({ role: m.role, content: m.text, context: m.context }));
    setMessages((m) => [...m, { role: "user", text: q }]);
    setQuestion("");
    setLoading(true);
    try {
      const res = await postChat(q, {}, history);
      setMessages((m) => [...m, { role: "assistant", text: res.answer, sources: res.sources, context: res.context }]);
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
            Ask things like "what's the top complaint category" or "show me reviews about refund problems".
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`chat-widget__message chat-widget__message--${m.role}`}>
            <div>{m.text}</div>
            {m.sources?.length > 0 && (
              <ul className="chat-widget__sources">
                {m.sources.map((s) => (
                  <li key={s.feedback_id}>[{s.feedback_id}] {s.snippet}</li>
                ))}
              </ul>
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
