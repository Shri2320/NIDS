"""Shared pydantic types.

PostgreSQL INET columns come back from asyncpg as ipaddress objects, and
DateTime columns are naive UTC. Plain `str` / `datetime` response fields reject
the former (-> HTTP 500) and the browser misreads the latter as local time.
"""
from datetime import datetime, timezone
from typing import Annotated, Any

from pydantic import AfterValidator, BeforeValidator


def _ip_to_str(value: Any) -> Any:
    if value is None or isinstance(value, str):
        return value
    # IPv4Interface / IPv6Interface expose the bare address as .ip
    return str(getattr(value, "ip", value))


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


IPStr = Annotated[str, BeforeValidator(_ip_to_str)]
UTCDateTime = Annotated[datetime, AfterValidator(_as_utc)]
