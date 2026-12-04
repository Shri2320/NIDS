from pydantic import BaseModel, ConfigDict
from typing import Optional
from schemas.types import IPStr, UTCDateTime


class AlertBase(BaseModel):
    alert_type: str
    severity: str
    src_ip: IPStr
    dst_ip: Optional[IPStr] = None
    src_port: Optional[int] = None
    dst_port: Optional[int] = None
    protocol: Optional[str] = None
    description: str
    details: Optional[str] = None
    rule_triggered: Optional[str] = None
    anomaly_score: Optional[int] = None


class AlertCreate(AlertBase):
    pass


class AlertResponse(AlertBase):
    id: int
    timestamp: UTCDateTime
    is_resolved: int = 0

    model_config = ConfigDict(from_attributes=True)
