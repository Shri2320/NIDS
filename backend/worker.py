import asyncio
import json
import time
from datetime import datetime, timezone, timedelta

import redis.asyncio as redis
from redis.exceptions import ResponseError
from sqlalchemy import insert, text

from database import async_session_maker
from models.packets import Packet
from models.alerts import Alert
from config import get_settings
from services import runtime_state, threat_tracker

settings = get_settings()

PACKET_BATCH = 2000        # rows pulled from Redis per queue per loop
ALERT_BATCH = 500
IDLE_SLEEP = 0.25          # seconds to wait when both queues are empty
PRUNE_INTERVAL = 300.0     # seconds between old-packet clean-ups


def parse_timestamp(ts):
    if isinstance(ts, (int, float)):
        return datetime.fromtimestamp(ts, tz=timezone.utc).replace(tzinfo=None)
    if isinstance(ts, str):
        try:
            return datetime.fromtimestamp(float(ts), tz=timezone.utc).replace(tzinfo=None)
        except ValueError:
            return datetime.fromisoformat(ts.replace("Z", "+00:00")).replace(tzinfo=None)
    return ts or datetime.now(timezone.utc).replace(tzinfo=None)


def normalize_record(record: dict) -> dict:
    # Alerts used to be saved without a timestamp, so they were stamped with the time
    # the worker got round to them. parse_timestamp(None) falls back to "now".
    record["timestamp"] = parse_timestamp(record.get("timestamp"))
    return record


async def pop_batch(client: redis.Redis, key: str, count: int) -> list:
    """Pop up to `count` items from the tail of the list (oldest first)."""
    try:
        items = await client.rpop(key, count)
    except ResponseError:
        # Redis < 6.2 has no RPOP count
        items = []
        for _ in range(count):
            item = await client.rpop(key)
            if not item:
                break
            items.append(item)
    return items or []


def _decode(items: list) -> list:
    records = []
    for raw in items:
        try:
            records.append(normalize_record(json.loads(raw)))
        except (ValueError, TypeError) as exc:
            print(f"Skipping malformed record: {exc}")
    return records


async def prune_old_packets(retention_hours: int) -> None:
    cutoff = datetime.utcnow() - timedelta(hours=retention_hours)
    deleted_total = 0
    while True:
        async with async_session_maker() as session:
            result = await session.execute(
                text(
                    "DELETE FROM packets WHERE id IN "
                    "(SELECT id FROM packets WHERE timestamp < :cutoff LIMIT 50000)"
                ),
                {"cutoff": cutoff},
            )
            await session.commit()
        deleted = result.rowcount or 0
        deleted_total += deleted
        if deleted < 50000:
            break
    if deleted_total:
        print(f"Pruned {deleted_total} packets older than {retention_hours}h")


async def process_redis_queues():
    while True:
        try:
            redis_client = redis.from_url(settings.redis_url, decode_responses=True)
            await redis_client.ping()
            print("Redis connection established.")
            break
        except Exception as e:
            print(f"Redis connection failed: {e}. Retrying in 5 seconds...")
            await asyncio.sleep(5)

    # Lifetime counters must exist before we start bumping them
    while True:
        try:
            async with async_session_maker() as session:
                await runtime_state.seed_counters(session, redis_client)
            break
        except Exception as e:
            print(f"Waiting for database: {e}. Retrying in 5 seconds...")
            await asyncio.sleep(5)

    print("Background worker started. Processing queues...")
    last_decay = last_prune = time.monotonic()

    while True:
        try:
            packets = _decode(await pop_batch(redis_client, "pending_packets", PACKET_BATCH))
            alerts = _decode(await pop_batch(redis_client, "pending_alerts", ALERT_BATCH))

            if packets:
                async with async_session_maker() as session:
                    await session.execute(insert(Packet), packets)
                    await session.commit()

            if alerts:
                async with async_session_maker() as session:
                    await session.execute(insert(Alert), alerts)
                    await session.commit()

            if packets or alerts:
                # Counters only move once the rows are safely committed
                await runtime_state.add_totals(
                    packets=len(packets),
                    bytes_=sum(p.get("packet_size", 0) or 0 for p in packets),
                    alerts=len(alerts),
                    r=redis_client,
                )
                async with async_session_maker() as session:
                    await threat_tracker.record_activity(session, packets, alerts)

            now = time.monotonic()
            if now - last_decay >= threat_tracker.DECAY_INTERVAL:
                last_decay = now
                async with async_session_maker() as session:
                    await threat_tracker.decay_scores(session)
            if now - last_prune >= PRUNE_INTERVAL:
                last_prune = now
                await prune_old_packets(settings.packet_retention_hours)

            if not packets and not alerts:
                await asyncio.sleep(IDLE_SLEEP)
        except Exception as e:
            print(f"Worker error: {e}")
            await asyncio.sleep(2)


if __name__ == "__main__":
    asyncio.run(process_redis_queues())
