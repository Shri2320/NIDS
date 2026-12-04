#!/usr/bin/env bash
# Wipes captured data for a clean start: Redis queues/counters + packets, alerts, threat actors.
# Stop ./scripts/start.sh first, then run this, then start again.
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
set -a; [ -f "$ROOT/backend/.env" ] && . "$ROOT/backend/.env"; set +a
DB_URL="${DATABASE_URL#postgresql+asyncpg://}"; DB_URL="postgresql://${DB_URL}"
redis-cli -u "${REDIS_URL:-redis://localhost:6379/0}" FLUSHDB
psql "$DB_URL" -c "TRUNCATE packets, alerts, threat_actors RESTART IDENTITY;"
echo "Done. Start again with ./scripts/start.sh"
