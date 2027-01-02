import { getToken, WS_URL } from './api';

export type RealtimeEvent = {
  type: string;
  [key: string]: unknown;
};

type Listener = (event: RealtimeEvent) => void;

class RealtimeClient {
  private ws: WebSocket | null = null;
  private listeners = new Set<Listener>();
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private backoffMs = 1000;
  private shouldRun = false;

  connect() {
    const tok = getToken();
    if (!tok) return;
    this.shouldRun = true;
    if (this.ws && (this.ws.readyState === WebSocket.OPEN || this.ws.readyState === WebSocket.CONNECTING)) {
      return;
    }
    try {
      const url = `${WS_URL}/ws?token=${encodeURIComponent(tok)}`;
      const socket = new WebSocket(url);
      this.ws = socket;

      socket.onopen = () => {
        this.backoffMs = 1000;
      };

      socket.onmessage = (evt) => {
        try {
          const data = JSON.parse(String(evt.data)) as RealtimeEvent;
          for (const fn of this.listeners) {
            try {
              fn(data);
            } catch {
              // isolate subscriber errors
            }
          }
        } catch {
          // ignore malformed frames
        }
      };

      socket.onclose = () => {
        this.ws = null;
        if (!this.shouldRun || !getToken()) return;
        const delay = this.backoffMs;
        this.backoffMs = Math.min(this.backoffMs * 2, 15000);
        this.reconnectTimer = setTimeout(() => this.connect(), delay);
      };

      socket.onerror = () => {
        // onclose handles reconnect
      };
    } catch {
      // ignore environment without WebSocket
    }
  }

  disconnect() {
    this.shouldRun = false;
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (this.ws) {
      try {
        this.ws.close();
      } catch {
        // noop
      }
      this.ws = null;
    }
  }

  subscribe(fn: Listener): () => void {
    this.listeners.add(fn);
    this.connect();
    return () => {
      this.listeners.delete(fn);
    };
  }

  send(payload: RealtimeEvent): boolean {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) return false;
    try {
      this.ws.send(JSON.stringify(payload));
      return true;
    } catch {
      return false;
    }
  }
}

export const realtime = new RealtimeClient();
