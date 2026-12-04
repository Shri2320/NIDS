from sqlalchemy import select, func, desc, text, and_
from sqlalchemy.ext.asyncio import AsyncSession
from models.packets import Packet
from models.alerts import Alert
from models.threat_actors import ThreatActor
from schemas.metrics import MetricsSummary, TimeSeriesData
from services import runtime_state
from config import get_settings
from typing import List
from datetime import datetime, timedelta

# Window used for the "current load" / throughput figures
RATE_WINDOW_SECONDS = 10


class MetricsService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_summary(self, minutes: int = 5) -> MetricsSummary:
        """Dashboard numbers.

        * total_packets / total_bytes / total_alerts: lifetime counters (Redis)
        * packets_per_second / bytes_per_second: last RATE_WINDOW_SECONDS seconds
        * active_alerts (+ severity split): unresolved alerts in the active window
        * active_threats: actors with score > 50 seen in the active window
        * top_* / alerts_by_*: the last `minutes` minutes
        """
        settings = get_settings()
        now = datetime.utcnow()
        since = now - timedelta(minutes=minutes)
        rate_since = now - timedelta(seconds=RATE_WINDOW_SECONDS)
        active_since = now - timedelta(minutes=settings.active_window_minutes)

        # Lifetime totals
        try:
            total_packets, total_bytes, total_alerts = await runtime_state.get_totals()
            emergency = await runtime_state.is_emergency_stop()
        except Exception:
            total_packets = total_bytes = total_alerts = 0
            emergency = False
        if total_packets == 0 and total_alerts == 0:
            # Counters not seeded (Redis restarted?) - rebuild them from the DB
            try:
                await runtime_state.seed_counters(self.db)
                total_packets, total_bytes, total_alerts = await runtime_state.get_totals()
            except Exception:
                pass

        # Current rate
        rate = (await self.db.execute(
            select(
                func.count(Packet.id),
                func.coalesce(func.sum(Packet.packet_size), 0),
            ).where(Packet.timestamp >= rate_since)
        )).one()
        pps = float(rate[0]) / RATE_WINDOW_SECONDS
        bps = float(rate[1]) / RATE_WINDOW_SECONDS

        # Active (unresolved, recent) alerts split by severity
        sev_rows = (await self.db.execute(
            select(Alert.severity, func.count(Alert.id))
            .where(and_(Alert.timestamp >= active_since, Alert.is_resolved == 0))
            .group_by(Alert.severity)
        )).all()
        sev = {r[0]: r[1] for r in sev_rows}
        active_alerts = sum(sev.values())

        active_threats = (await self.db.execute(
            select(func.count(ThreatActor.id)).where(
                ThreatActor.threat_score > 50,
                ThreatActor.last_seen >= active_since,
            )
        )).scalar() or 0

        top_protocols = await self.db.execute(
            select(Packet.protocol, func.count(Packet.id).label("count"))
            .where(Packet.timestamp >= since)
            .group_by(Packet.protocol)
            .order_by(desc("count"))
            .limit(10)
        )

        top_src_ips = await self.db.execute(
            select(Packet.src_ip, func.count(Packet.id).label("count"))
            .where(Packet.timestamp >= since)
            .group_by(Packet.src_ip)
            .order_by(desc("count"))
            .limit(10)
        )

        top_dst_ports = await self.db.execute(
            select(Packet.dst_port, func.count(Packet.id).label("count"))
            .where(Packet.timestamp >= since, Packet.dst_port.isnot(None))
            .group_by(Packet.dst_port)
            .order_by(desc("count"))
            .limit(10)
        )

        alerts_by_type = await self.db.execute(
            select(Alert.alert_type, func.count(Alert.id).label("count"))
            .where(Alert.timestamp >= since)
            .group_by(Alert.alert_type)
            .order_by(desc("count"))
        )

        alerts_by_severity = await self.db.execute(
            select(Alert.severity, func.count(Alert.id).label("count"))
            .where(Alert.timestamp >= since)
            .group_by(Alert.severity)
        )

        return MetricsSummary(
            total_packets=total_packets,
            total_bytes=total_bytes,
            total_alerts=total_alerts,
            packets_per_second=pps,
            bytes_per_second=bps,
            rate_window_seconds=RATE_WINDOW_SECONDS,
            active_alerts=active_alerts,
            critical_alerts=sev.get("Critical", 0),
            high_alerts=sev.get("High", 0),
            medium_alerts=sev.get("Medium", 0),
            low_alerts=sev.get("Low", 0),
            active_window_minutes=settings.active_window_minutes,
            active_threats=active_threats,
            emergency_stop=emergency,
            top_protocols=[{"protocol": p.protocol, "count": p.count} for p in top_protocols],
            top_source_ips=[{"ip": str(p.src_ip), "count": p.count} for p in top_src_ips],
            top_destination_ports=[{"port": p.dst_port, "count": p.count} for p in top_dst_ports],
            alerts_by_type=[{"type": a.alert_type, "count": a.count} for a in alerts_by_type],
            alerts_by_severity=[{"severity": a.severity, "count": a.count} for a in alerts_by_severity],
        )

    async def get_packets_timeseries(self, minutes: int = 60, interval_seconds: int = 60) -> List[TimeSeriesData]:
        since = datetime.utcnow() - timedelta(minutes=minutes)
        result = await self.db.execute(
            text(f"""
                SELECT
                    to_timestamp((extract(epoch from timestamp)::bigint / {int(interval_seconds)}) * {int(interval_seconds)})
                        AT TIME ZONE 'UTC' AS bucket,
                    count(*) AS value
                FROM packets
                WHERE timestamp >= :since
                GROUP BY bucket
                ORDER BY bucket
            """),
            {"since": since},
        )
        return [
            TimeSeriesData(timestamp=row.bucket, value=row.value)
            for row in result.all()
        ]

    async def get_alerts_timeseries(self, minutes: int = 60, interval_seconds: int = 60) -> List[TimeSeriesData]:
        since = datetime.utcnow() - timedelta(minutes=minutes)
        result = await self.db.execute(
            text(f"""
                SELECT
                    to_timestamp((extract(epoch from timestamp)::bigint / {int(interval_seconds)}) * {int(interval_seconds)})
                        AT TIME ZONE 'UTC' AS bucket,
                    count(*) AS value,
                    severity AS label
                FROM alerts
                WHERE timestamp >= :since
                GROUP BY bucket, severity
                ORDER BY bucket
            """),
            {"since": since},
        )
        return [
            TimeSeriesData(timestamp=row.bucket, value=row.value, label=row.label)
            for row in result.all()
        ]
