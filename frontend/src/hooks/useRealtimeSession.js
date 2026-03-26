import { useCallback, useEffect, useRef, useState } from "react";

const SAMPLE_RATE = 24000;

export function useRealtimeSession() {
  const [status, setStatus] = useState("disconnected"); // disconnected | connecting | connected
  const [messages, setMessages] = useState([]);
  const [toolActivity, setToolActivity] = useState([]);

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
    setMessages([]);
    setToolActivity([]);

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { sampleRate: SAMPLE_RATE, channelCount: 1, echoCancellation: true },
      });
      streamRef.current = stream;

      const audioCtx = new AudioContext({ sampleRate: SAMPLE_RATE });
      audioCtxRef.current = audioCtx;

      // Recorder worklet
      await audioCtx.audioWorklet.addModule("/audio-recorder.worklet.js");
      const recorderNode = new AudioWorkletNode(audioCtx, "recorder-processor");
      recorderNodeRef.current = recorderNode;

      const source = audioCtx.createMediaStreamSource(stream);
      source.connect(recorderNode);

      // Playback worklet
      await audioCtx.audioWorklet.addModule("/audio-playback.worklet.js");
      const playbackNode = new AudioWorkletNode(audioCtx, "playback-processor");
      playbackNodeRef.current = playbackNode;
      playbackNode.connect(audioCtx.destination);

      // WebSocket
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

        // Start sending mic audio
        recorderNode.port.onmessage = (e) => {
          if (ws.readyState === WebSocket.OPEN) {
            const b64 = arrayBufferToBase64(e.data);
            ws.send(JSON.stringify({ type: "audio", data: b64 }));
          }
        };
      };

      ws.onmessage = (e) => {
        const msg = JSON.parse(e.data);
        handleServerMessage(msg, playbackNode, setMessages, setToolActivity);
      };

      ws.onerror = () => {
        cleanup();
      };

      ws.onclose = () => {
        cleanup();
      };
    } catch (err) {
      console.error("Failed to connect:", err);
      cleanup();
    }
  }, [status, cleanup]);

  const disconnect = useCallback(() => {
    cleanup();
  }, [cleanup]);

  const sendText = useCallback(
    (text) => {
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({ type: "message", text }));
      }
    },
    []
  );

  useEffect(() => {
    return () => cleanup();
  }, [cleanup]);

  return { status, messages, toolActivity, connect, disconnect, sendText };
}

function handleServerMessage(msg, playbackNode, setMessages, setToolActivity) {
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
    case "transcript": {
      setMessages((prev) => [
        ...prev,
        { role: msg.role, text: msg.text, id: msg.item_id },
      ]);
      break;
    }
    case "tool_start": {
      setToolActivity((prev) => [
        ...prev,
        { type: "start", tool: msg.tool_name, args: msg.arguments, ts: Date.now() },
      ]);
      break;
    }
    case "tool_end": {
      setToolActivity((prev) => [
        ...prev,
        { type: "end", tool: msg.tool_name, output: msg.output, ts: Date.now() },
      ]);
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
