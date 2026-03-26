import React, { useEffect, useRef } from "react";

export function ChatPanel({ timeline, status }) {
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [timeline]);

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
        <div key={i} className={`chat-item ${item.kind}`}>
          {item.kind === "message" && (
            <div className={`message ${item.role}`}>
              <div className="message-role">
                {item.role === "user" ? "You" : "Agent"}
              </div>
              <div className="message-text">
                {item.pending ? (
                  <span className="pending-transcript">
                    <span className="pulse-dot" /> Listening...
                  </span>
                ) : (
                  item.text
                )}
              </div>
            </div>
          )}
          {item.kind === "tool" && (
            <div className="tool-event">
              <span className="tool-badge">{item.tool}</span>
              {item.status === "running" && (
                <>
                  <span className="tool-status running">running...</span>
                  {item.args && (
                    <details className="tool-args">
                      <summary>Query</summary>
                      <pre>{item.args}</pre>
                    </details>
                  )}
                </>
              )}
              {item.status === "done" && item.output && (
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
