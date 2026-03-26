import React from "react";
import { ChatPanel } from "./components/ChatPanel";
import { Controls } from "./components/Controls";
import { useRealtimeSession } from "./hooks/useRealtimeSession";

export default function App() {
  const { status, timeline, connect, disconnect, sendText, clearChat } =
    useRealtimeSession();

  return (
    <div className="app">
      <header className="app-header">
        <h1>Realtime Voice Agent</h1>
        <div className={`status-badge ${status}`}>{status}</div>
      </header>

      <main className="app-main">
        <ChatPanel timeline={timeline} status={status} />
      </main>

      <footer className="app-footer">
        <Controls
          status={status}
          onConnect={connect}
          onDisconnect={disconnect}
          onSendText={sendText}
          onClearChat={clearChat}
        />
      </footer>
    </div>
  );
}
