import React, { useState } from "react";

export function Controls({ status, onConnect, onDisconnect, onSendText, onClearChat }) {
  const [text, setText] = useState("");

  const handleSend = () => {
    if (text.trim()) {
      onSendText(text.trim());
      setText("");
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const isConnected = status === "connected";
  const isConnecting = status === "connecting";

  return (
    <div className="controls">
      <div className="controls-row">
        {!isConnected ? (
          <button
            className="btn btn-primary"
            onClick={onConnect}
            disabled={isConnecting}
          >
            {isConnecting ? (
              <>
                <span className="spinner" /> Connecting...
              </>
            ) : (
              <>
                <MicIcon /> Start Voice Session
              </>
            )}
          </button>
        ) : (
          <>
            <button className="btn btn-secondary" onClick={onClearChat}>
              Clear Chat
            </button>
            <button className="btn btn-danger" onClick={onDisconnect}>
              <StopIcon /> End Session
            </button>
          </>
        )}
      </div>

      {isConnected && (
        <div className="text-input-row">
          <input
            type="text"
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Or type a question..."
            className="text-input"
          />
          <button
            className="btn btn-secondary"
            onClick={handleSend}
            disabled={!text.trim()}
          >
            Send
          </button>
        </div>
      )}
    </div>
  );
}

function MicIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z" />
      <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
      <line x1="12" y1="19" x2="12" y2="23" />
      <line x1="8" y1="23" x2="16" y2="23" />
    </svg>
  );
}

function StopIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor">
      <rect x="4" y="4" width="16" height="16" rx="2" />
    </svg>
  );
}
