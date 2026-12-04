#!/usr/bin/env bash
# One-time setup (macOS/Homebrew or Debian/Ubuntu). Run from project root: ./scripts/setup.sh
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ "$OSTYPE" == darwin* ]]; then
  command -v brew >/dev/null || { echo "Install Homebrew first: https://brew.sh"; exit 1; }
  brew list postgresql@16 >/dev/null 2>&1 || brew install postgresql@16
  brew list redis >/dev/null 2>&1 || brew install redis
  brew list libpcap >/dev/null 2>&1 || brew install libpcap
  brew services start postgresql@16
  brew services start redis
  export PATH="$(brew --prefix postgresql@16)/bin:$PATH"
else
  sudo apt-get update
  sudo apt-get install -y postgresql redis-server libpcap-dev gcc libpq-dev
  sudo service postgresql start
  sudo service redis-server start
fi

command -v uv >/dev/null || pip install uv
command -v node >/dev/null || { echo "Install Node.js 18+ (https://nodejs.org) then re-run"; exit 1; }

echo "Waiting for PostgreSQL..."
for i in {1..20}; do pg_isready -q && break; sleep 1; done

# Create DB role + database (ignore if they already exist)
if [[ "$OSTYPE" == darwin* ]]; then PSQL="psql postgres"; else PSQL="sudo -u postgres psql"; fi
$PSQL -tc "SELECT 1 FROM pg_roles WHERE rolname='security_user'" | grep -q 1 || \
  $PSQL -c "CREATE ROLE security_user LOGIN PASSWORD 'security_pass';"
$PSQL -tc "SELECT 1 FROM pg_database WHERE datname='security_analytics'" | grep -q 1 || \
  $PSQL -c "CREATE DATABASE security_analytics OWNER security_user;"

echo "Installing Python dependencies..."
(cd backend && rm -rf .venv && uv sync --python 3.12)
(cd sniffer && rm -rf .venv && uv sync --python 3.12)

echo "Installing frontend dependencies..."
(cd frontend && npm install)

echo "Setup complete. Start everything with: ./scripts/start.sh"
