import { useCallback, useEffect, useRef, useState } from "react";

const SAMPLE_RATE = 24000;

export function useRealtimeSession() {
  const [status, setStatus] = useState("disconnected");
  const [timeline, setTimeline] = useState([]);

  const wsRef = useRef(null);
  const audioCtxRef = useRef(null);
  const recorderNodeRef = useRef(null);
  const playbackNodeRef = useRef(null);
  const streamRef = useRef(null);

  const cleanup = useCallback(() => {
    if (recorderNodeRef.current) {
      recorderNodeRef.current.disconnect();
      recorderNodeRef.current = null;
    }
    if (playbackNodeRef.current) {
      playbackNodeRef.current.disconnect();
      playbackNodeRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (audioCtxRef.current) {
      audioCtxRef.current.close();
      audioCtxRef.current = null;
    }
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
    setStatus("disconnected");
  }, []);

  const connect = useCallback(async () => {
    if (status === "connected" || status === "connecting") return;
    setStatus("connecting");
    setTimeline([]);

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { sampleRate: SAMPLE_RATE, channelCount: 1, echoCancellation: true },
      });
      streamRef.current = stream;

      const audioCtx = new AudioContext({ sampleRate: SAMPLE_RATE });
      audioCtxRef.current = audioCtx;

      await audioCtx.audioWorklet.addModule("/audio-recorder.worklet.js");
      const recorderNode = new AudioWorkletNode(audioCtx, "recorder-processor");
      recorderNodeRef.current = recorderNode;

      const source = audioCtx.createMediaStreamSource(stream);
      source.connect(recorderNode);

      await audioCtx.audioWorklet.addModule("/audio-playback.worklet.js");
      const playbackNode = new AudioWorkletNode(audioCtx, "playback-processor");
      playbackNodeRef.current = playbackNode;
      playbackNode.connect(audioCtx.destination);

      const apiUrl = import.meta.env.VITE_API_URL;
      let wsUrl;
      if (apiUrl) {
        wsUrl = apiUrl.replace(/^http/, "ws") + "/ws";
      } else {
        const wsProtocol = window.location.protocol === "https:" ? "wss:" : "ws:";
        wsUrl = `${wsProtocol}//${window.location.host}/ws`;
      }
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        setStatus("connected");
        recorderNode.port.onmessage = (e) => {
          if (ws.readyState === WebSocket.OPEN) {
            const b64 = arrayBufferToBase64(e.data);
            ws.send(JSON.stringify({ type: "audio", data: b64 }));
          }
        };
      };

      ws.onmessage = (e) => {
        const msg = JSON.parse(e.data);
        handleServerMessage(msg, playbackNode, setTimeline);
      };

      ws.onerror = () => cleanup();
      ws.onclose = () => cleanup();
    } catch (err) {
      console.error("Failed to connect:", err);
      cleanup();
    }
  }, [status, cleanup]);

  const disconnect = useCallback(() => cleanup(), [cleanup]);

  const sendText = useCallback((text) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "message", text }));
    }
  }, []);

  useEffect(() => {
    return () => cleanup();
  }, [cleanup]);

  const clearChat = useCallback(() => setTimeline([]), []);

  return { status, timeline, connect, disconnect, sendText, clearChat };
}

function handleServerMessage(msg, playbackNode, setTimeline) {
  switch (msg.type) {
    case "audio": {
      const raw = base64ToArrayBuffer(msg.data);
      playbackNode.port.postMessage(raw, [raw]);
      break;
    }
    case "audio_interrupted": {
      playbackNode.port.postMessage("flush");
      break;
    }
    case "user_turn_started": {
      setTimeline((prev) => {
        if (prev.some((e) => e.kind === "message" && e.id === msg.item_id)) {
          return prev;
        }
        return [
          ...prev,
          {
            kind: "message",
            role: "user",
            text: msg.text || "",
            id: msg.item_id,
            pending: !msg.text,
            ts: Date.now(),
          },
        ];
      });
      break;
    }
    case "transcript": {
      if (msg.is_partial) {
        // Assistant streaming -- accumulate delta in-place by item_id
        setTimeline((prev) => {
          const idx = prev.findLastIndex(
            (e) => e.kind === "message" && e.id === msg.item_id
          );
          if (idx >= 0) {
            const updated = [...prev];
            updated[idx] = {
              ...updated[idx],
              text: updated[idx].text + msg.text,
            };
            return updated;
          }
          return [
            ...prev,
            {
              kind: "message",
              role: "assistant",
              text: msg.text,
              id: msg.item_id,
              ts: Date.now(),
            },
          ];
        });
      } else if (msg.role === "user") {
        if (!msg.text || !msg.text.trim()) break;
        // Fill in the placeholder created by user_turn_started
        setTimeline((prev) => {
          const idx = prev.findIndex(
            (e) => e.kind === "message" && e.id === msg.item_id
          );
          if (idx >= 0) {
            const updated = [...prev];
            updated[idx] = {
              ...updated[idx],
              text: msg.text,
              pending: false,
            };
            return updated;
          }
          // Fallback: no placeholder found, append
          return [
            ...prev,
            {
              kind: "message",
              role: "user",
              text: msg.text,
              id: msg.item_id,
              ts: Date.now(),
            },
          ];
        });
      }
      break;
    }
    case "tool_start": {
      setTimeline((prev) => [
        ...prev,
        {
          kind: "tool",
          status: "running",
          tool: msg.tool_name,
          args: msg.arguments,
          output: null,
          ts: Date.now(),
        },
      ]);
      break;
    }
    case "tool_end": {
      setTimeline((prev) => {
        const idx = prev.findLastIndex(
          (e) => e.kind === "tool" && e.tool === msg.tool_name && e.status === "running"
        );
        if (idx >= 0) {
          const updated = [...prev];
          updated[idx] = {
            ...updated[idx],
            status: "done",
            output: msg.output,
          };
          return updated;
        }
        return [
          ...prev,
          {
            kind: "tool",
            status: "done",
            tool: msg.tool_name,
            args: msg.arguments,
            output: msg.output,
            ts: Date.now(),
          },
        ];
      });
      break;
    }
    case "error": {
      console.error("Server error:", msg.message);
      break;
    }
    default:
      break;
  }
}

function arrayBufferToBase64(buffer) {
  const bytes = new Uint8Array(buffer);
  let binary = "";
  for (let i = 0; i < bytes.length; i++) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary);
}

function base64ToArrayBuffer(base64) {
  const binary = atob(base64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes.buffer;
}
