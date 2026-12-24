import { useEffect, useRef } from "react";
import { useAppStore } from "@/store/useAppStore";

function resolveWsUrl(): string {
  const configured = import.meta.env.VITE_WS_URL;
  if (configured) return configured;
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}/ws/live`;
}

export function useLiveWebSocket() {
  const wsRef = useRef<WebSocket | null>(null);
  const retryRef = useRef<number | null>(null);
  const {
    setWsConnected,
    setSession,
    pushTranscript,
    updateLevel,
    updateServiceStatus,
    setUsageLive,
    setSendWsCommand,
  } = useAppStore();

  useEffect(() => {
    let closedByUnmount = false;

    const connect = () => {
      if (closedByUnmount) return;
      try {
        const ws = new WebSocket(resolveWsUrl());
        wsRef.current = ws;

        ws.onopen = () => {
          setWsConnected(true);
          setSendWsCommand((payload) => {
            if (ws.readyState === WebSocket.OPEN) {
              ws.send(JSON.stringify(payload));
            }
          });
        };

        ws.onmessage = (event) => {
          try {
            const msg = JSON.parse(event.data);
            switch (msg.type) {
              case "session_state":
                setSession(msg.data);
                break;
              case "transcript":
                pushTranscript(msg.data);
                break;
              case "audio_level":
                updateLevel(msg.data);
                break;
              case "service_status":
                updateServiceStatus(msg.data.component, msg.data.status, msg.data.message);
                break;
              case "usage_update":
                setUsageLive(msg.data);
                break;
              case "health_snapshot":
                Object.entries(msg.data || {}).forEach(([key, val]) => {
                  const v = val as { status: string; message: string };
                  updateServiceStatus(key, v.status, v.message);
                });
                break;
              default:
                break;
            }
          } catch {
            /* ignore malformed frame */
          }
        };

        ws.onclose = () => {
          setWsConnected(false);
          setSendWsCommand(null);
          if (!closedByUnmount) {
            retryRef.current = window.setTimeout(connect, 2500);
          }
        };

        ws.onerror = () => {
          ws.close();
        };
      } catch {
        retryRef.current = window.setTimeout(connect, 3000);
      }
    };

    connect();
    return () => {
      closedByUnmount = true;
      if (retryRef.current) window.clearTimeout(retryRef.current);
      wsRef.current?.close();
    };
  }, [
    setWsConnected,
    setSession,
    pushTranscript,
    updateLevel,
    updateServiceStatus,
    setUsageLive,
    setSendWsCommand,
  ]);
}
