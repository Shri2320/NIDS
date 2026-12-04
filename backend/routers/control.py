"""System controls - currently the emergency stop."""
from fastapi import APIRouter, HTTPException
from services import runtime_state

router = APIRouter(prefix="/api/control", tags=["control"])


async def _status() -> dict:
    try:
        active = await runtime_state.is_emergency_stop()
        since = await runtime_state.emergency_stop_since() if active else None
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Redis unavailable: {exc}")
    return {"emergency_stop": active, "since": since}


@router.get("/status")
async def get_status():
    return await _status()


@router.post("/emergency-stop")
async def emergency_stop():
    """Halt packet capture / simulation immediately. Already-queued data is still saved."""
    try:
        await runtime_state.set_emergency_stop(True)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Redis unavailable: {exc}")
    return await _status()


@router.post("/resume")
async def resume():
    """Lift the emergency stop and let capture continue."""
    try:
        await runtime_state.set_emergency_stop(False)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Redis unavailable: {exc}")
    return await _status()
