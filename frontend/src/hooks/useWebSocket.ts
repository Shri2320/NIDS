import { useState, useEffect, useRef, useCallback } from 'react';

export interface Metrics {
  total_packets: number;
  total_bytes: number;
  total_alerts: number;
  packets_per_second: number;
  bytes_per_second: number;
  rate_window_seconds: number;
  active_alerts: number;
  critical_alerts: number;
  high_alerts: number;
  medium_alerts: number;
  low_alerts: number;
  active_window_minutes: number;
  active_threats: number;
  emergency_stop: boolean;
}

const MAX_PACKETS = 100;
const MAX_ALERTS = 50;
const FLUSH_MS = 250;      // batch websocket messages so React renders ~4x/s, not per packet
const POLL_MS = 2000;      // metrics refresh interval

export function useWebSocket() {
  const [packets, setPackets] = useState<any[]>([]);
  const [alerts, setAlerts] = useState<any[]>([]);
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [emergencyStop, setEmergencyStop] = useState(false);
  const [connected, setConnected] = useState(false);
  const [apiError, setApiError] = useState<string | null>(null);
  const [controlBusy, setControlBusy] = useState(false);

  const packetBuf = useRef<any[]>([]);
  const alertBuf = useRef<any[]>([]);
  const seq = useRef(0);

  // ---- live stream (with automatic reconnect) --------------------------------
  useEffect(() => {
    let socket: WebSocket | null = null;
    let retryTimer: ReturnType<typeof setTimeout> | undefined;
    let retryDelay = 1000;
    let closed = false;

    const connect = () => {
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
      socket = new WebSocket(`${protocol}//${window.location.host}/ws/live`);

      socket.onopen = () => {
        retryDelay = 1000;
        setConnected(true);
      };

      socket.onmessage = (event) => {
        let data: any;
        try {
          data = JSON.parse(event.data);
        } catch {
          return;
        }
        if (data.type === 'control') {
          setEmergencyStop(!!data.emergency_stop);
        } else if (data.alert_type) {
          alertBuf.current.push({ ...data, _k: ++seq.current });
        } else if (data.src_ip) {
          packetBuf.current.push(data);
        }
      };

      socket.onclose = () => {
        setConnected(false);
        if (!closed) {
          retryTimer = setTimeout(connect, retryDelay);
          retryDelay = Math.min(retryDelay * 2, 5000);
        }
      };

      socket.onerror = () => socket?.close();
    };

    connect();

    const flush = setInterval(() => {
      if (packetBuf.current.length) {
        const batch = packetBuf.current.reverse(); // newest first
        packetBuf.current = [];
        setPackets((prev) => [...batch, ...prev].slice(0, MAX_PACKETS));
      }
      if (alertBuf.current.length) {
        const batch = alertBuf.current.reverse();
        alertBuf.current = [];
        setAlerts((prev) => [...batch, ...prev].slice(0, MAX_ALERTS));
      }
    }, FLUSH_MS);

    return () => {
      closed = true;
      clearTimeout(retryTimer);
      clearInterval(flush);
      socket?.close();
    };
  }, []);

  // ---- metrics polling ---------------------------------------------------------
  const fetchMetrics = useCallback(async () => {
    try {
      const response = await fetch('/api/metrics/summary');
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data: Metrics = await response.json();
      setMetrics(data);
      setEmergencyStop(!!data.emergency_stop);
      setApiError(null);
    } catch (error) {
      setApiError(error instanceof Error ? error.message : 'Failed to fetch metrics');
    }
  }, []);

  useEffect(() => {
    fetchMetrics();
    const interval = setInterval(fetchMetrics, POLL_MS);
    return () => clearInterval(interval);
  }, [fetchMetrics]);

  // ---- emergency stop ------------------------------------------------------------
  const setEmergency = useCallback(
    async (active: boolean) => {
      setControlBusy(true);
      try {
        const res = await fetch(`/api/control/${active ? 'emergency-stop' : 'resume'}`, {
          method: 'POST',
        });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const status = await res.json();
        setEmergencyStop(!!status.emergency_stop);
        setApiError(null);
        await fetchMetrics();
      } catch (error) {
        setApiError(error instanceof Error ? error.message : 'Control request failed');
      } finally {
        setControlBusy(false);
      }
    },
    [fetchMetrics],
  );

  return { packets, alerts, metrics, emergencyStop, connected, apiError, controlBusy, setEmergency };
}
