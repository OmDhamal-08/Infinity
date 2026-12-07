import type { BackendConnection, WsEnvelope } from "@/types/api";

export interface EventSocketCallbacks {
  onMessage: (envelope: WsEnvelope) => void;
  onStatusChange: (connected: boolean) => void;
}

export class InfinityEventSocket {
  private readonly conn: BackendConnection;
  private readonly callbacks: EventSocketCallbacks;
  private ws: WebSocket | null = null;
  private stopped = false;
  private reconnectTimer: number | null = null;
  private pingTimer: number | null = null;
  private backoffMs = 1000;

  constructor(conn: BackendConnection, callbacks: EventSocketCallbacks) {
    this.conn = conn;
    this.callbacks = callbacks;
  }

  start(): void {
    this.stopped = false;
    this.connect();
  }

  stop(): void {
    this.stopped = true;
    this.clearTimers();
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
    this.callbacks.onStatusChange(false);
  }

  private clearTimers(): void {
    if (this.reconnectTimer !== null) {
      window.clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (this.pingTimer !== null) {
      window.clearInterval(this.pingTimer);
      this.pingTimer = null;
    }
  }

  private connect(): void {
    if (this.stopped) return;
    this.clearTimers();

    const socket = new WebSocket(this.conn.ws_url);
    this.ws = socket;

    socket.onopen = () => {
      socket.send(JSON.stringify({ type: "auth", token: this.conn.token }));
    };

    socket.onmessage = (event: MessageEvent<string>) => {
      try {
        const parsed = JSON.parse(event.data) as WsEnvelope;
        if (parsed.type === "auth.ok") {
          this.backoffMs = 1000;
          this.callbacks.onStatusChange(true);
          this.pingTimer = window.setInterval(() => {
            if (socket.readyState === WebSocket.OPEN) {
              socket.send(JSON.stringify({ type: "ping" }));
            }
          }, 25000);
        }
        this.callbacks.onMessage(parsed);
      } catch {
        // Ignore malformed frames.
      }
    };

    socket.onclose = () => {
      this.clearTimers();
      this.callbacks.onStatusChange(false);
      if (!this.stopped) {
        const delay = this.backoffMs;
        this.backoffMs = Math.min(this.backoffMs * 2, 10000);
        this.reconnectTimer = window.setTimeout(() => this.connect(), delay);
      }
    };

    socket.onerror = () => {
      socket.close();
    };
  }
}
