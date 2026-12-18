"use client";

import { useEffect, useRef } from "react";
import { authStore } from "./auth";

const WS_BASE =
  (process.env.NEXT_PUBLIC_API_BASE || "/api/backend").replace(/^http/, "ws");

/**
 * Connect to the inbox WebSocket; call `onMessage` on every server push.
 * Falls back gracefully — if WS fails the caller keeps its polling timer.
 */
export function useInboxWs(onMessage: () => void): void {
  const cbRef = useRef(onMessage);
  cbRef.current = onMessage;

  useEffect(() => {
    let ws: WebSocket | null = null;
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
    let alive = true;

    function connect() {
      const token = authStore.access;
      if (!token || !alive) return;
      const url = `${WS_BASE}/v1/inbox/ws?token=${encodeURIComponent(token)}`;
      ws = new WebSocket(url);

      ws.onmessage = (ev) => {
        if (ev.data === "ping") return;
        cbRef.current();
      };

      ws.onclose = () => {
        ws = null;
        if (alive) reconnectTimer = setTimeout(connect, 5_000);
      };

      ws.onerror = () => {
        ws?.close();
      };
    }

    connect();
    return () => {
      alive = false;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      ws?.close();
    };
  }, []);
}
