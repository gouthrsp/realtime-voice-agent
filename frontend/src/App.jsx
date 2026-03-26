import React from "react";
import { ChatPanel } from "./components/ChatPanel";
import { Controls } from "./components/Controls";
import { useRealtimeSession } from "./hooks/useRealtimeSession";

export default function App() {
  const { status, messages, toolActivity, connect, disconnect, sendText } =
    useRealtimeSession();

  return (
    <div className="app">
      <header className="app-header">
        <h1>Realtime Voice Agent</h1>
        <div className={`status-badge ${status}`}>{status}</div>
      </header>

      <main className="app-main">
        <ChatPanel
          messages={messages}
          toolActivity={toolActivity}
          status={status}
        />
      </main>

      <footer className="app-footer">
        <Controls
          status={status}
          onConnect={connect}
          onDisconnect={disconnect}
          onSendText={sendText}
        />
      </footer>
    </div>
  );
}
