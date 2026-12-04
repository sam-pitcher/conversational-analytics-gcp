// Minimal chat UI for the Conversational Analytics backend's /chat SSE endpoint.
// See ../references/frontend-ux.md for the full component checklist (data
// tables, Vega-Lite charts, debug drawer, session sidebar, etc) and
// ../references/feedback-capture.md for the star-rating control below.
import { useState } from "react";
import Feedback from "./frontend_feedback.jsx";
import DataTable from "./frontend_data_table.jsx";

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL || "http://localhost:8080";

// Tags feedback submissions to a browser tab session — this template's
// backend is stateless (see backend_sse_relay.py), so it isn't sent to
// /chat itself. Pair with ChatRequest.conversation_reference (see
// ../references/data-agent-context.md) if you want multi-turn context too.
const sessionId = crypto.randomUUID();

export default function Chat() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [thinking, setThinking] = useState(false);

  async function sendMessage() {
    if (!input.trim()) return;
    const userText = input;
    const turnId = crypto.randomUUID();
    setMessages((m) => [...m, { role: "user", text: userText, turnId }]);
    setInput("");
    setThinking(true);

    try {
      const res = await fetch(`${BACKEND_URL}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: userText }),
      });

      if (!res.ok || !res.body) {
        throw new Error(`Chat request failed (${res.status})`);
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      const processEvent = (rawEvent) => {
        const dataLines = rawEvent
          .split(/\r?\n/)
          .filter((l) => l.startsWith("data:"))
          .map((l) => l.replace(/^data:\s?/, ""));
        const joined = dataLines.join("\n").trim();
        if (joined) handleMessage(JSON.parse(joined), userText, turnId);
      };

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const events = buffer.split(/\r?\n\r?\n/);
        buffer = events.pop() ?? "";
        for (const event of events) {
          processEvent(event);
        }
      }

      // Flush any trailing bytes/event left at EOF.
      buffer += decoder.decode();
      if (buffer.trim()) {
        processEvent(buffer);
      }
    } catch (err) {
      setMessages((m) => [
        ...m,
        { role: "error", text: `Error: ${err.message || "Request failed"}`, turnId },
      ]);
    } finally {
      setThinking(false);
    }
  }

  function handleMessage(payload, question, turnId) {
    if (payload.error) {
      setMessages((m) => [...m, { role: "error", text: `Error: ${payload.error}`, turnId }]);
      return;
    }

    const text = payload.systemMessage?.text;
    if (text) {
      // textType serializes as an int or a string depending on the SDK version.
      if (text.textType === "FINAL_RESPONSE" || text.textType === 1) {
        const answer = text.parts?.join("");
        setMessages((m) => [...m, { role: "agent", text: answer, turnId, question }]);
      }
      return;
    }

    // A single question typically produces a "query dispatched" data message
    // first (query only, no result yet), and Looker sources may emit internal
    // `_sample_values` helper queries — skip both before rendering a table.
    const dataMsg = payload.systemMessage?.data;
    const queryName = dataMsg?.query?.name || "";
    if (queryName.endsWith("_sample_values")) return;
    if (dataMsg?.result) {
      setMessages((m) => [...m, { role: "data", result: dataMsg.result, turnId }]);
    }
  }

  return (
    <div>
      <div className="thread">
        {messages.map((m, i) => (
          <div key={i} className={m.role}>
            {m.role === "data" ? <DataTable result={m.result} /> : m.text}
            {m.role === "agent" && (
              <Feedback sessionId={sessionId} turnId={m.turnId} question={m.question} answer={m.text} />
            )}
          </div>
        ))}
        {thinking && <div className="thinking">Thinking...</div>}
      </div>
      <input
        value={input}
        onChange={(e) => setInput(e.target.value)}
        onKeyDown={(e) => e.key === "Enter" && sendMessage()}
      />
      <button onClick={sendMessage}>Send</button>
    </div>
  );
}
