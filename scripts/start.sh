#!/usr/bin/env bash
# Starts backend API, backend worker, sniffer and frontend. Ctrl+C stops all.
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
mkdir -p logs
PIDS=()
trap 'echo; echo "Stopping..."; kill "${PIDS[@]}" 2>/dev/null; exit 0' INT TERM

if [[ "$OSTYPE" == darwin* ]]; then
  brew services start postgresql@16 >/dev/null 2>&1
  brew services start redis >/dev/null 2>&1
fi

(cd backend  && uv run uvicorn main:app --host 127.0.0.1 --port 8001 --reload > ../logs/backend.log 2>&1) & PIDS+=($!)
sleep 4   # let the API create tables first
(cd backend  && uv run python worker.py > ../logs/worker.log 2>&1) & PIDS+=($!)
if [[ "$SIMULATION_MODE" == "live" ]]; then
  (cd sniffer && sudo -E uv run python sniffer.py > ../logs/sniffer.log 2>&1) & PIDS+=($!)
else
  (cd sniffer && SIMULATION_MODE=always uv run python sniffer.py > ../logs/sniffer.log 2>&1) & PIDS+=($!)
fi
(cd frontend && npm run dev > ../logs/frontend.log 2>&1) & PIDS+=($!)

echo "NetSec Analysis running:"
echo "  Dashboard : http://localhost:3000"
echo "  API docs  : http://localhost:8001/docs"
echo "  Logs      : $ROOT/logs/"
wait