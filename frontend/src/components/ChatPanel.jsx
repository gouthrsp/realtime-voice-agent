import React, { useEffect, useRef } from "react";

export function ChatPanel({ messages, toolActivity, status }) {
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, toolActivity]);

  const timeline = buildTimeline(messages, toolActivity);

  return (
    <div className="chat-panel">
      {status === "disconnected" && timeline.length === 0 && (
        <div className="empty-state">
          <div className="empty-icon">
            <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" opacity="0.4">
              <path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z" />
              <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
              <line x1="12" y1="19" x2="12" y2="23" />
              <line x1="8" y1="23" x2="16" y2="23" />
            </svg>
          </div>
          <h2>Realtime Voice Agent</h2>
          <p>Click "Start Voice Session" and ask questions about the dataset.</p>
        </div>
      )}

      {status === "connected" && timeline.length === 0 && (
        <div className="empty-state">
          <div className="listening-indicator">
            <span className="pulse-dot" />
          </div>
          <p>Listening... Ask a question about the dataset.</p>
        </div>
      )}

      {timeline.map((item, i) => (
        <div key={i} className={`chat-item ${item.type}`}>
          {item.type === "message" && (
            <div className={`message ${item.role}`}>
              <div className="message-role">
                {item.role === "user" ? "You" : "Agent"}
              </div>
              <div className="message-text">{item.text}</div>
            </div>
          )}
          {item.type === "tool" && (
            <div className="tool-event">
              <span className="tool-badge">{item.tool}</span>
              {item.status === "start" && (
                <span className="tool-status running">running...</span>
              )}
              {item.status === "end" && item.output && (
                <details className="tool-output">
                  <summary>Result</summary>
                  <pre>{item.output}</pre>
                </details>
              )}
            </div>
          )}
        </div>
      ))}

      <div ref={bottomRef} />
    </div>
  );
}

function buildTimeline(messages, toolActivity) {
  const items = [];

  for (const msg of messages) {
    items.push({
      type: "message",
      role: msg.role,
      text: msg.text,
      ts: 0,
    });
  }

  for (const ta of toolActivity) {
    items.push({
      type: "tool",
      tool: ta.tool,
      status: ta.type,
      output: ta.output,
      ts: ta.ts,
    });
  }

  return items;
}
