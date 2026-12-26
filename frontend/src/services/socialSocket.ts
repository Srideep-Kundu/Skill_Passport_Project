import { apiUrl } from "../api/client";

export type SocialSocketEvent = {
  type: string;
  user_id?: string;
  payload?: Record<string, unknown>;
  ts?: number;
};

type EventListener = (event: SocialSocketEvent) => void;

class SocialSocketManager {
  private ws: WebSocket | null = null;
  private token: string | null = null;
  private listeners = new Set<EventListener>();
  private reconnectAttempts = 0;
  private reconnectTimer: number | null = null;
  private heartbeatTimer: number | null = null;
  private manuallyClosed = false;

  connect(token: string) {
    if (
      typeof window === "undefined" ||
      typeof WebSocket === "undefined" ||
      import.meta.env.MODE === "test"
    ) {
      return;
    }
    if (this.ws && this.token === token && this.ws.readyState <= WebSocket.OPEN) {
      return;
    }
    this.disconnect();
    this.token = token;
    this.manuallyClosed = false;
    this.openSocket();
  }

  private openSocket() {
    if (!this.token || this.manuallyClosed) return;
    const wsBase = apiUrl.replace(/^http/i, "ws");
    const url = `${wsBase}/social/ws?token=${encodeURIComponent(this.token)}`;
    try {
      const socket = new WebSocket(url);
      this.ws = socket;

      socket.onopen = () => {
        this.reconnectAttempts = 0;
        if (this.heartbeatTimer !== null) {
          window.clearInterval(this.heartbeatTimer);
        }
        this.heartbeatTimer = window.setInterval(() => {
          if (this.ws?.readyState === WebSocket.OPEN) {
            this.ws.send(JSON.stringify({ type: "ping" }));
          }
        }, 25000);
      };

      socket.onmessage = (evt) => {
        try {
          const parsed = JSON.parse(String(evt.data || "{}")) as SocialSocketEvent;
          this.listeners.forEach((cb) => cb(parsed));
        } catch {
          // Ignore non-JSON frame
        }
      };

      socket.onclose = () => {
        if (this.heartbeatTimer !== null) {
          window.clearInterval(this.heartbeatTimer);
          this.heartbeatTimer = null;
        }
        if (!this.manuallyClosed && this.token) {
          const delayMs = Math.min(15000, 1000 * Math.pow(2, this.reconnectAttempts));
          this.reconnectAttempts += 1;
          this.reconnectTimer = window.setTimeout(() => this.openSocket(), delayMs);
        }
      };
    } catch {
      // Fallback gracefully in restricted environments
    }
  }

  subscribe(listener: EventListener): () => void {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  }

  sendEvent(data: Record<string, unknown>): boolean {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(data));
      return true;
    }
    return false;
  }

  disconnect() {
    this.manuallyClosed = true;
    if (this.reconnectTimer !== null) {
      window.clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (this.heartbeatTimer !== null) {
      window.clearInterval(this.heartbeatTimer);
      this.heartbeatTimer = null;
    }
    if (this.ws) {
      try {
        this.ws.close();
      } catch {
        // Ignore close errors
      }
      this.ws = null;
    }
  }
}

export const socialSocket = new SocialSocketManager();
