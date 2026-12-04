from pydantic import BaseModel, ConfigDict
from typing import Optional
from schemas.types import IPStr, UTCDateTime


class PacketBase(BaseModel):
    src_ip: IPStr
    dst_ip: IPStr
    src_port: Optional[int] = None
    dst_port: Optional[int] = None
    protocol: str
    packet_size: int
    tcp_flags: Optional[str] = None
    payload_size: Optional[int] = None
    direction: Optional[str] = None
    is_suspicious: int = 0
    anomaly_score: Optional[int] = None


class PacketCreate(PacketBase):
    pass


class PacketResponse(PacketBase):
    id: int
    timestamp: UTCDateTime

    model_config = ConfigDict(from_attributes=True)
