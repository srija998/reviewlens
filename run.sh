#!/usr/bin/env bash
# Starts PostgreSQL, the FastAPI backend, and the Vite frontend together.
# Ctrl-C stops the backend and frontend (PostgreSQL is left running).
#
#   ./run.sh
set -euo pipefail

cd "$(dirname "$0")"
ROOT="$PWD"

PG_BIN="/Applications/Postgres.app/Contents/Versions/latest/bin"
BACKEND_PORT="${BACKEND_PORT:-8001}"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"

# DATABASE_URL comes from .env; fall back to the same default the app uses.
DATABASE_URL="$(grep -E '^DATABASE_URL=' .env 2>/dev/null | tail -1 | cut -d= -f2- || true)"
DATABASE_URL="${DATABASE_URL:-postgresql://localhost:5432/reviewlens}"
DB_NAME="${DATABASE_URL##*/}"
DB_NAME="${DB_NAME%%\?*}"

log()  { printf '\033[1;34m==>\033[0m %s\n' "$1"; }
warn() { printf '\033[1;33m==>\033[0m %s\n' "$1"; }
die()  { printf '\033[1;31m==>\033[0m %s\n' "$1" >&2; exit 1; }

# --- Ports --------------------------------------------------------------------
# Fail early and clearly: uvicorn would otherwise exit with a bare "Address already in use"
# while Vite silently slid to another port, leaving a half-running stack.
port_busy() { lsof -nP -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1; }

for port_var in BACKEND_PORT FRONTEND_PORT; do
  port="${!port_var}"
  if port_busy "$port"; then
    owner="$(lsof -nP -iTCP:"$port" -sTCP:LISTEN -Fc 2>/dev/null | sed -n 's/^c//p' | head -1)"
    die "Port $port ($port_var) is already in use by '${owner:-unknown}'.
      ReviewLens is probably already running. Stop it first, or pick another port:
        $port_var=$((port + 1)) ./run.sh"
  fi
done

# --- PostgreSQL ---------------------------------------------------------------
if [ -d "$PG_BIN" ]; then
  export PATH="$PG_BIN:$PATH"
fi
command -v pg_isready >/dev/null || die "PostgreSQL client tools not found. Install Postgres.app or add psql to PATH."

if pg_isready -q 2>/dev/null; then
  log "PostgreSQL already running."
else
  log "Starting PostgreSQL..."
  PGDATA="$(ls -d "$HOME/Library/Application Support/Postgres/"var-* 2>/dev/null | sort -V | tail -1 || true)"
  [ -n "$PGDATA" ] || die "No PostgreSQL data directory found. Open Postgres.app once to create one."
  pg_ctl -D "$PGDATA" -l "$ROOT/.postgres.log" start >/dev/null

  for _ in $(seq 1 30); do
    pg_isready -q 2>/dev/null && break
    sleep 1
  done
  pg_isready -q 2>/dev/null || die "PostgreSQL did not become ready. See .postgres.log"
  log "PostgreSQL started."
fi

if ! psql -lqt 2>/dev/null | cut -d\| -f1 | grep -qw "$DB_NAME"; then
  log "Creating database '$DB_NAME'..."
  createdb "$DB_NAME"
fi

# --- Python env ---------------------------------------------------------------
[ -d .venv ] || die "No .venv found. Create it: python3 -m venv .venv && .venv/bin/pip install -r backend/requirements.txt"
# shellcheck disable=SC1091
source .venv/bin/activate

log "Applying database schema..."
(cd backend && python db.py)

# --- Frontend deps ------------------------------------------------------------
if [ ! -d frontend/node_modules ]; then
  log "Installing frontend dependencies..."
  (cd frontend && npm install)
fi

# --- Start servers ------------------------------------------------------------
PIDS=()
cleanup() {
  trap - INT TERM EXIT
  log "Shutting down..."
  for pid in "${PIDS[@]:-}"; do
    [ -n "$pid" ] || continue
    pkill -P "$pid" 2>/dev/null || true   # uvicorn --reload / vite worker children
    kill "$pid" 2>/dev/null || true
  done
  wait 2>/dev/null || true
}
trap cleanup INT TERM EXIT

log "Starting backend on http://localhost:$BACKEND_PORT ..."
# exec so $! is the server itself, not the wrapping subshell.
(cd backend && exec uvicorn main:app --reload --port "$BACKEND_PORT") &
PIDS+=($!)

for _ in $(seq 1 40); do
  curl -sf "http://localhost:$BACKEND_PORT/health" >/dev/null 2>&1 && break
  sleep 0.5
done
curl -sf "http://localhost:$BACKEND_PORT/health" >/dev/null 2>&1 \
  && log "Backend healthy." \
  || warn "Backend not responding yet; it may still be loading the embedding model."

log "Starting frontend on http://localhost:$FRONTEND_PORT ..."
(cd frontend && exec npm run dev -- --port "$FRONTEND_PORT") &
PIDS+=($!)

printf '\n'
log "ReviewLens is running:"
printf '      frontend  http://localhost:%s\n' "$FRONTEND_PORT"
printf '      backend   http://localhost:%s/docs\n' "$BACKEND_PORT"
printf '      Press Ctrl-C to stop.\n\n'

wait
