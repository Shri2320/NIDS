from sqlalchemy import select, func, desc, and_, update
from sqlalchemy.ext.asyncio import AsyncSession
from models.alerts import Alert
from config import get_settings
from schemas.alerts import AlertCreate
from typing import List, Optional
from datetime import datetime, timedelta


class AlertService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, alert: AlertCreate) -> Alert:
        db_alert = Alert(**alert.model_dump())
        self.db.add(db_alert)
        await self.db.commit()
        await self.db.refresh(db_alert)
        return db_alert

    async def create_batch(self, alerts: List[AlertCreate]) -> List[Alert]:
        db_alerts = [Alert(**a.model_dump()) for a in alerts]
        self.db.add_all(db_alerts)
        await self.db.commit()
        for a in db_alerts:
            await self.db.refresh(a)
        return db_alerts

    @staticmethod
    def _filters(severity: Optional[str] = None, status: str = "all",
                 search: Optional[str] = None) -> list:
        """WHERE clauses shared by the list and stats queries.

        status: "all" | "active" (unresolved + inside the active window) | "resolved"
        """
        conds = []
        if severity and severity.lower() != "all":
            conds.append(Alert.severity == severity)
        if status == "active":
            since = datetime.utcnow() - timedelta(minutes=get_settings().active_window_minutes)
            conds.append(and_(Alert.is_resolved == 0, Alert.timestamp >= since))
        elif status == "resolved":
            conds.append(Alert.is_resolved == 1)
        if search:
            term = search.strip().replace("%", "").replace("_", "")
            if term:
                pattern = f"%{term}%"
                conds.append(
                    func.host(Alert.src_ip).like(pattern) | func.host(Alert.dst_ip).like(pattern)
                )
        return conds

    async def get_recent(self, limit: int = 100, offset: int = 0, severity: Optional[str] = None,
                         status: str = "all", search: Optional[str] = None) -> List[Alert]:
        result = await self.db.execute(
            select(Alert)
            .where(*self._filters(severity, status, search))
            .order_by(desc(Alert.timestamp), desc(Alert.id))
            .limit(limit)
            .offset(offset)
        )
        return result.scalars().all()

    async def count(self, severity: Optional[str] = None, status: str = "all",
                    search: Optional[str] = None) -> int:
        result = await self.db.execute(
            select(func.count(Alert.id)).where(*self._filters(severity, status, search))
        )
        return result.scalar() or 0

    async def get_by_severity(self, severity: str, limit: int = 100) -> List[Alert]:
        return await self.get_recent(limit=limit, severity=severity)

    async def get_unresolved(self, limit: int = 100) -> List[Alert]:
        return await self.get_recent(limit=limit, status="active")

    async def get_stats(self, minutes: Optional[int] = None) -> dict:
        """Counts for the Alerts page header. `minutes` limits the by_* breakdowns."""
        settings = get_settings()
        active_since = datetime.utcnow() - timedelta(minutes=settings.active_window_minutes)
        base = []
        if minutes:
            base.append(Alert.timestamp >= datetime.utcnow() - timedelta(minutes=minutes))

        sev_rows = (await self.db.execute(
            select(Alert.severity, func.count(Alert.id)).where(*base).group_by(Alert.severity)
        )).all()
        severity_counts = {r[0]: r[1] for r in sev_rows}

        type_rows = (await self.db.execute(
            select(Alert.alert_type, func.count(Alert.id)).where(*base).group_by(Alert.alert_type)
        )).all()
        type_counts = {r[0]: r[1] for r in type_rows}

        active_rows = (await self.db.execute(
            select(Alert.severity, func.count(Alert.id))
            .where(Alert.is_resolved == 0, Alert.timestamp >= active_since)
            .group_by(Alert.severity)
        )).all()
        active_by_sev = {r[0]: r[1] for r in active_rows}

        resolved = (await self.db.execute(
            select(func.count(Alert.id)).where(*base, Alert.is_resolved == 1)
        )).scalar() or 0

        return {
            "by_severity": severity_counts,
            "by_type": type_counts,
            "total": sum(severity_counts.values()),
            "active": sum(active_by_sev.values()),
            "active_by_severity": active_by_sev,
            "active_window_minutes": settings.active_window_minutes,
            "resolved": resolved,
        }

    async def mark_resolved(self, alert_id: int) -> Optional[Alert]:
        result = await self.db.execute(select(Alert).where(Alert.id == alert_id))
        alert = result.scalar_one_or_none()
        if alert:
            alert.is_resolved = 1
            await self.db.commit()
            await self.db.refresh(alert)
        return alert

    async def resolve_all_active(self) -> int:
        result = await self.db.execute(
            update(Alert)
            .where(*self._filters(status="active"))
            .values(is_resolved=1)
        )
        await self.db.commit()
        return result.rowcount or 0
