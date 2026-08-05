type TelemetryCallback = (data: any) => void;
type AlertCallback = (data: any) => void;
type VoidCallback = () => void;

class WebSocketManager {
  private ws: WebSocket | null = null;
  private url: string;
  private reconnectDelay: number = 1000;
  private maxReconnectDelay: number = 30000;
  private telemetryCallbacks: TelemetryCallback[] = [];
  private alertCallbacks: AlertCallback[] = [];
  private connectCallbacks: VoidCallback[] = [];
  private disconnectCallbacks: VoidCallback[] = [];
  private intentionalClose: boolean = false;

  constructor() {
    const protocol = typeof window !== 'undefined' && window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const host = typeof window !== 'undefined' ? window.location.host : 'localhost:3000';
    this.url = `${protocol}//${host}/ws`;
  }

  connect() {
    if (this.ws?.readyState === WebSocket.OPEN) return;

    this.intentionalClose = false;
    this.ws = new WebSocket(this.url);

    this.ws.onopen = () => {
      this.reconnectDelay = 1000;
      this.connectCallbacks.forEach(cb => cb());
    };

    this.ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        switch (msg.type) {
          case 'telemetry':
            this.telemetryCallbacks.forEach(cb => cb(msg.data));
            break;
          case 'alert':
            this.alertCallbacks.forEach(cb => cb(msg.data));
            break;
          case 'snapshot':
            this.telemetryCallbacks.forEach(cb => cb(msg.data));
            break;
        }
      } catch {}
    };

    this.ws.onclose = () => {
      this.disconnectCallbacks.forEach(cb => cb());
      if (!this.intentionalClose) {
        setTimeout(() => this.connect(), this.reconnectDelay);
        this.reconnectDelay = Math.min(this.reconnectDelay * 2, this.maxReconnectDelay);
      }
    };

    this.ws.onerror = () => {
      this.ws?.close();
    };
  }

  disconnect() {
    this.intentionalClose = true;
    this.ws?.close();
    this.ws = null;
  }

  onTelemetry(cb: TelemetryCallback) {
    this.telemetryCallbacks.push(cb);
    return () => { this.telemetryCallbacks = this.telemetryCallbacks.filter(c => c !== cb); };
  }

  onAlert(cb: AlertCallback) {
    this.alertCallbacks.push(cb);
    return () => { this.alertCallbacks = this.alertCallbacks.filter(c => c !== cb); };
  }

  onConnect(cb: VoidCallback) {
    this.connectCallbacks.push(cb);
    return () => { this.connectCallbacks = this.connectCallbacks.filter(c => c !== cb); };
  }

  onDisconnect(cb: VoidCallback) {
    this.disconnectCallbacks.push(cb);
    return () => { this.disconnectCallbacks = this.disconnectCallbacks.filter(c => c !== cb); };
  }

  send(data: any) {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(data));
    }
  }
}

const wsManager = new WebSocketManager();
export default wsManager;