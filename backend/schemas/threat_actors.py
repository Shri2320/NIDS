from pydantic import BaseModel, ConfigDict
from typing import Optional
from schemas.types import IPStr, UTCDateTime


class ThreatActorResponse(BaseModel):
    id: int
    ip: IPStr
    first_seen: UTCDateTime
    last_seen: UTCDateTime
    total_packets: int
    total_alerts: int
    threat_score: float
    categories: Optional[str] = None
    country: Optional[str] = None
    city: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    is_blocked: int

    model_config = ConfigDict(from_attributes=True)
