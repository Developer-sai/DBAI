/**
 * SSE helper for DBAI real-time alert notifications.
 *
 * Usage:
 *   const sub = subscribeToAlerts("user123", (event) => console.log(event));
 *   // later...
 *   sub.close();
 */

const BASE = process.env.NEXT_PUBLIC_DBAI_API_URL || "http://localhost:7089";

export interface SSEAlertEvent {
  type: "alert_triggered" | "heartbeat";
  alert_id?: string;
  alert_name?: string;
  value?: number;
  threshold?: number;
  operator?: string;
  timestamp?: string;
  message?: string;
}

export interface AlertSubscription {
  close: () => void;
}

export function subscribeToAlerts(
  userId: string,
  onEvent: (event: SSEAlertEvent) => void,
  onError?: (error: Event) => void
): AlertSubscription {
  const url = `${BASE}/alerts/stream?user_id=${encodeURIComponent(userId)}`;
  const source = new EventSource(url);

  source.onmessage = (e) => {
    try {
      const data = JSON.parse(e.data) as SSEAlertEvent;
      onEvent(data);
    } catch {
      // ignore parse errors
    }
  };

  if (onError) {
    source.onerror = onError;
  }

  return {
    close: () => source.close(),
  };
}
