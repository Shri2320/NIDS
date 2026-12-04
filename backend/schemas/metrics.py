from pydantic import BaseModel
from typing import Optional, List
from schemas.types import UTCDateTime


class TimeSeriesData(BaseModel):
    timestamp: UTCDateTime
    value: float
    label: Optional[str] = None


class MetricsSummary(BaseModel):
    # Lifetime totals (kept in Redis, so they survive packet pruning)
    total_packets: int
    total_bytes: int
    total_alerts: int            # every alert ever raised
    # Live figures
    packets_per_second: float    # rolling window (see rate_window_seconds)
    bytes_per_second: float
    rate_window_seconds: int
    # Alerts that are unresolved and inside the active window
    active_alerts: int
    critical_alerts: int
    high_alerts: int
    medium_alerts: int
    low_alerts: int
    active_window_minutes: int
    # Threat actors with score > 50 that were seen inside the active window
    active_threats: int
    # Emergency stop state
    emergency_stop: bool = False
    top_protocols: List[dict]
    top_source_ips: List[dict]
    top_destination_ports: List[dict]
    alerts_by_type: List[dict]
    alerts_by_severity: List[dict]
