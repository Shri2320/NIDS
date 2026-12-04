# NetSec Analysis (Phase 2 - no Docker, no ML)

Services: FastAPI backend + worker, Scapy sniffer/simulator, React dashboard.
Needs local PostgreSQL 16, Redis (6.2+), Python 3.12 (uv downloads it automatically), uv, Node 18+.

    ./scripts/setup.sh     # once
    ./scripts/start.sh     # run everything -> http://localhost:3000

Live capture instead of simulation: `SIMULATION_MODE=live ./scripts/start.sh` (asks for sudo).

## What the dashboard numbers mean

| Card | Meaning |
|---|---|
| Total Packets | Every packet captured since the system started (lifetime counter in Redis, bumped by the worker after the row is saved). Sub-line: packets/s over the last 10 s. |
| Active Alerts | Alerts that are **unresolved** and from the last `ACTIVE_WINDOW_MINUTES` (default 60). Sub-line: how many of those are Critical / High. |
| Active Threats | Source IPs with a threat score above 50 that were seen inside the active window. |
| Throughput | Bytes/s over the last 10 s; sub-line is the lifetime byte total. |
| Current Load (header) | Packets/s over the last 10 s. |

Threat score: each alert raises its source IP's score (Critical +20, High +10, Medium +5, Low +2, max 100) and every
source cools down 5 % every 10 s. See `backend/services/threat_tracker.py`.

The rules engine only re-fires a rule for the same source/flow after a cooldown (30-300 s), so one scan produces one alert
instead of one per packet.

## Emergency stop

The red **EMERGENCY STOP** button in the header halts packet capture / simulation immediately. It sets a flag in Redis
(`system:emergency_stop`) that the sniffer checks several times a second, so it works for both simulation and live capture.
While it is on, Current Load drops to 0, a banner is shown on every open dashboard, and the button turns into **RESUME**.
Anything already queued is still saved; nothing new is captured until you resume.

API: `GET /api/control/status`, `POST /api/control/emergency-stop`, `POST /api/control/resume`.

ML worker and Docker are planned for the next phase.
