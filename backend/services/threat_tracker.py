"""Turns the alert / packet stream into ThreatActor rows.

Nothing used to write to the ``threat_actors`` table, which is why the
dashboard's Active Threats card was permanently 0 and the geo map was empty.
"""
from collections import defaultdict
from datetime import datetime
from typing import Dict, Iterable, List

from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from models.threat_actors import ThreatActor

# How much one alert raises its source's threat score (score is capped at 100)
SEVERITY_SCORE = {"Critical": 20.0, "High": 10.0, "Medium": 5.0, "Low": 2.0}
# Every DECAY_INTERVAL seconds the score of every actor is multiplied by this
DECAY_FACTOR = 0.95
DECAY_INTERVAL = 10.0

# Deterministic fake geo-IP so the map has something to plot in simulation mode
_CITIES = [
    ("US", "New York", 40.7128, -74.0060),
    ("GB", "London", 51.5074, -0.1278),
    ("RU", "Moscow", 55.7558, 37.6173),
    ("CN", "Beijing", 39.9042, 116.4074),
    ("IN", "Mumbai", 19.0760, 72.8777),
    ("BR", "São Paulo", -23.5505, -46.6333),
    ("AU", "Sydney", -33.8688, 151.2093),
    ("AE", "Dubai", 25.2048, 55.2708),
    ("SG", "Singapore", 1.3521, 103.8198),
    ("CA", "Toronto", 43.6532, -79.3832),
    ("DE", "Berlin", 52.5200, 13.4050),
    ("JP", "Tokyo", 35.6762, 139.6503),
]


def _geo_for(ip: str):
    try:
        key = int(ip.split(".")[-1])
    except ValueError:
        key = sum(ord(c) for c in ip)
    return _CITIES[key % len(_CITIES)]


def _is_private(ip: str) -> bool:
    return ip.startswith(("10.", "192.168.", "127.")) or (
        ip.startswith("172.") and 16 <= int(ip.split(".")[1] or 0) <= 31
    )


async def record_activity(
    db: AsyncSession,
    packets: Iterable[dict],
    alerts: Iterable[dict],
) -> None:
    """Upsert one ThreatActor row per source IP seen in this batch."""
    per_ip: Dict[str, dict] = defaultdict(
        lambda: {"packets": 0, "alerts": 0, "score": 0.0, "cats": set()}
    )
    for p in packets:
        per_ip[p["src_ip"]]["packets"] += 1
    for a in alerts:
        e = per_ip[a["src_ip"]]
        e["alerts"] += 1
        e["score"] += SEVERITY_SCORE.get(a.get("severity"), 1.0)
        e["cats"].add(a.get("alert_type", "Unknown"))

    # Only keep sources that did something suspicious; otherwise every ordinary
    # client would get a row.
    rows: List[dict] = []
    now = datetime.utcnow()
    for ip, e in per_ip.items():
        if e["alerts"] == 0:
            continue
        country, city, lat, lon = _geo_for(ip)
        rows.append({
            "ip": ip,
            "first_seen": now,
            "last_seen": now,
            "total_packets": e["packets"],
            "total_alerts": e["alerts"],
            "threat_score": min(100.0, e["score"]),
            "categories": ",".join(sorted(e["cats"]))[:500],
            "country": country,
            "city": city,
            "latitude": lat,
            "longitude": lon,
            "is_blocked": 0,
        })
    if not rows:
        return

    stmt = pg_insert(ThreatActor).values(rows)
    stmt = stmt.on_conflict_do_update(
        index_elements=[ThreatActor.ip],
        set_={
            "last_seen": now,
            "total_packets": ThreatActor.total_packets + stmt.excluded.total_packets,
            "total_alerts": ThreatActor.total_alerts + stmt.excluded.total_alerts,
            "threat_score": text("LEAST(100, threat_actors.threat_score + EXCLUDED.threat_score)"),
            # merge category lists without duplicates (column is 500 chars)
            "categories": text(
                "LEFT(COALESCE((SELECT string_agg(DISTINCT c, ',') FROM unnest(string_to_array("
                "COALESCE(threat_actors.categories, '') || ',' || EXCLUDED.categories, ',')) AS c "
                "WHERE c <> ''), ''), 500)"
            ),
        },
    )
    await db.execute(stmt)
    await db.commit()


async def decay_scores(db: AsyncSession) -> None:
    """Cool actors down over time so 'active threats' reflects what is happening now."""
    await db.execute(
        text("UPDATE threat_actors SET threat_score = CASE WHEN threat_score * :f < 0.5 THEN 0 "
             "ELSE threat_score * :f END WHERE threat_score > 0"),
        {"f": DECAY_FACTOR},
    )
    await db.commit()
