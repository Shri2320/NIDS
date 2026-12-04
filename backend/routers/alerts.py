from fastapi import APIRouter, Depends, Query, HTTPException, Response
from sqlalchemy.ext.asyncio import AsyncSession
from database import get_db
from services.alert_service import AlertService
from schemas.alerts import AlertResponse
from typing import List, Optional

router = APIRouter(prefix="/api/alerts", tags=["alerts"])

STATUS_PATTERN = "^(all|active|resolved)$"


@router.get("/", response_model=List[AlertResponse])
async def get_alerts(
    response: Response,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    severity: Optional[str] = Query(None),
    status: str = Query("all", pattern=STATUS_PATTERN),
    search: Optional[str] = Query(None, max_length=64),
    db: AsyncSession = Depends(get_db),
):
    """Newest first. `X-Total-Count` carries the number of rows matching the filters."""
    service = AlertService(db)
    response.headers["X-Total-Count"] = str(await service.count(severity, status, search))
    return await service.get_recent(
        limit=limit, offset=offset, severity=severity, status=status, search=search
    )


@router.get("/unresolved", response_model=List[AlertResponse])
async def get_unresolved_alerts(
    limit: int = Query(100, ge=1, le=1000),
    db: AsyncSession = Depends(get_db),
):
    service = AlertService(db)
    return await service.get_unresolved(limit=limit)


@router.get("/stats")
async def get_alert_stats(
    minutes: Optional[int] = Query(None, ge=1, le=10080),
    db: AsyncSession = Depends(get_db),
):
    service = AlertService(db)
    return await service.get_stats(minutes=minutes)


@router.post("/resolve-all")
async def resolve_all_alerts(db: AsyncSession = Depends(get_db)):
    service = AlertService(db)
    return {"message": "Active alerts resolved", "resolved": await service.resolve_all_active()}


@router.post("/{alert_id}/resolve")
async def resolve_alert(
    alert_id: int,
    db: AsyncSession = Depends(get_db),
):
    service = AlertService(db)
    alert = await service.mark_resolved(alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    return {"message": "Alert resolved", "alert_id": alert_id}
