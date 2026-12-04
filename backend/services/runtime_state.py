"""Shared runtime state kept in Redis.

Used by the API, the worker and (via the same key names) the sniffer:

* ``system:emergency_stop``  - "1" while traffic capture is halted
* ``stats:packets_total`` / ``stats:bytes_total`` / ``stats:alerts_total``
  - lifetime counters, bumped by the worker after rows are committed
"""
import json
import time
from typing import Optional, Tuple

import redis.asyncio as redis
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from models.packets import Packet
from models.alerts import Alert

EMERGENCY_KEY = "system:emergency_stop"
EMERGENCY_META_KEY = "system:emergency_stop_meta"
CONTROL_CHANNEL = "control"

PACKETS_TOTAL = "stats:packets_total"
BYTES_TOTAL = "stats:bytes_total"
ALERTS_TOTAL = "stats:alerts_total"

_client: Optional[redis.Redis] = None


def get_redis() -> redis.Redis:
    global _client
    if _client is None:
        _client = redis.from_url(get_settings().redis_url, decode_responses=True)
    return _client


# ---------------------------------------------------------------- emergency stop
async def is_emergency_stop(r: Optional[redis.Redis] = None) -> bool:
    r = r or get_redis()
    try:
        return (await r.get(EMERGENCY_KEY)) == "1"
    except Exception:
        return False


async def set_emergency_stop(active: bool, r: Optional[redis.Redis] = None) -> dict:
    r = r or get_redis()
    state = {"type": "control", "emergency_stop": active, "timestamp": time.time()}
    if active:
        await r.set(EMERGENCY_KEY, "1")
        await r.set(EMERGENCY_META_KEY, json.dumps({"since": state["timestamp"]}))
    else:
        await r.delete(EMERGENCY_KEY, EMERGENCY_META_KEY)
    # Tell every connected dashboard right away
    await r.publish(CONTROL_CHANNEL, json.dumps(state))
    return state


async def emergency_stop_since(r: Optional[redis.Redis] = None) -> Optional[float]:
    r = r or get_redis()
    raw = await r.get(EMERGENCY_META_KEY)
    if not raw:
        return None
    try:
        return json.loads(raw).get("since")
    except Exception:
        return None


# ---------------------------------------------------------------- lifetime counters
async def seed_counters(db: AsyncSession, r: Optional[redis.Redis] = None) -> None:
    """Initialise any missing counter from what is already in the database.

    SET NX, so existing counters are never overwritten.
    """
    r = r or get_redis()
    missing = [k for k in (PACKETS_TOTAL, BYTES_TOTAL, ALERTS_TOTAL) if not await r.exists(k)]
    if not missing:
        return
    if PACKETS_TOTAL in missing or BYTES_TOTAL in missing:
        row = (await db.execute(
            select(func.count(Packet.id), func.coalesce(func.sum(Packet.packet_size), 0))
        )).one()
        await r.setnx(PACKETS_TOTAL, int(row[0]))
        await r.setnx(BYTES_TOTAL, int(row[1]))
    if ALERTS_TOTAL in missing:
        n = (await db.execute(select(func.count(Alert.id)))).scalar() or 0
        await r.setnx(ALERTS_TOTAL, int(n))


async def add_totals(packets: int = 0, bytes_: int = 0, alerts: int = 0,
                     r: Optional[redis.Redis] = None) -> None:
    r = r or get_redis()
    pipe = r.pipeline()
    if packets:
        pipe.incrby(PACKETS_TOTAL, packets)
    if bytes_:
        pipe.incrby(BYTES_TOTAL, bytes_)
    if alerts:
        pipe.incrby(ALERTS_TOTAL, alerts)
    await pipe.execute()


async def get_totals(r: Optional[redis.Redis] = None) -> Tuple[int, int, int]:
    r = r or get_redis()
    p, b, a = await r.mget(PACKETS_TOTAL, BYTES_TOTAL, ALERTS_TOTAL)
    return int(p or 0), int(b or 0), int(a or 0)
