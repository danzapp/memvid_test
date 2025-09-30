#!/usr/bin/env bash
set -euo pipefail

# Minimal restart helper for Memvid demo
# - Kills processes bound to API/WEB ports
# - Restarts in local dev mode (uvicorn + next dev) or via docker compose
#
# Usage examples:
#   bash scripts/restart.sh            # auto-detect (docker if docker-compose.yml exists)
#   bash scripts/restart.sh --local    # force local dev
#   bash scripts/restart.sh --docker   # force docker compose
#   bash scripts/restart.sh --stop     # only stop blocking processes
#   bash scripts/restart.sh --ports 9000 4000

API_PORT=9000
WEB_PORT=4000
MODE="auto"   # auto | local | docker
STOP_ONLY=false
DOCKER_ENSURE=true
SERVICES=""   # comma-separated list for docker (e.g., backend,frontend)
# Optional dev conveniences (skip installs by default to avoid failures blocking startup)
DO_PIP=false
DO_NPM=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    --local)  MODE="local"; shift ;;
    --docker) MODE="docker"; shift ;;
    --docker-only) MODE="docker"; DOCKER_ENSURE=false; shift ;;
    --stop)   STOP_ONLY=true; shift ;;
    --ports)
      API_PORT="${2:-9000}"
      WEB_PORT="${3:-4000}"
      shift 3 ;;
    --services)
      SERVICES="${2:-}"
      shift 2 ;;
    --pip) DO_PIP=true; shift ;;
    --npm) DO_NPM=true; shift ;;
    *) echo "Unknown arg: $1"; exit 1 ;;
  esac
done

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
LOG_DIR="$ROOT_DIR/logs"
BACKEND_LOG="$LOG_DIR/backend.log"
FRONTEND_LOG="$LOG_DIR/frontend.log"

kill_port() {
  local port="$1"
  if command -v lsof >/dev/null 2>&1; then
    local pids
    # macOS/Linux: list PIDs listening on the port
    pids=$(lsof -ti tcp:"$port" || true)
    if [[ -n "${pids}" ]]; then
      echo "Killing processes on port ${port}: ${pids}" >&2
      # shellcheck disable=SC2086
      kill -9 ${pids} || true
    else
      echo "No process listening on port ${port}" >&2
    fi
  else
    echo "lsof not available; skipping kill for port ${port}" >&2
  fi
}

stop_blockers() {
  kill_port "$API_PORT"
  kill_port "$WEB_PORT"
}

docker_running() {
  docker info >/dev/null 2>&1
}

ensure_docker() {
  if docker_running; then
    return 0
  fi
  echo "Docker daemon not available. Attempting to start..." >&2

  OS="$(uname -s)"
  if [[ "$OS" == "Darwin" ]]; then
    # Try Docker Desktop
    if ! pgrep -xq Docker; then
      open -g -a Docker || true
    fi
    # Try Colima as an alternative context
    if command -v colima >/dev/null 2>&1; then
      colima start >/dev/null 2>&1 || true
    fi
    # Wait up to 90s for daemon
    for i in $(seq 1 90); do
      if docker_running; then break; fi
      sleep 1
    done
    if ! docker_running; then
      echo "Docker daemon still unavailable. Please open Docker Desktop and retry." >&2
      return 1
    fi
  elif [[ "$OS" == "Linux" ]]; then
    # Try to start via systemd if permitted (no sudo by default)
    if command -v systemctl >/dev/null 2>&1; then
      systemctl --user start docker >/dev/null 2>&1 || true
      systemctl start docker >/dev/null 2>&1 || true
    fi
    for i in $(seq 1 30); do
      if docker_running; then break; fi
      sleep 1
    done
    if ! docker_running; then
      echo "Docker daemon not running. Start it (e.g., 'sudo systemctl start docker') then rerun." >&2
      return 1
    fi
  else
    echo "Unsupported OS for auto-start. Start Docker manually and retry." >&2
    return 1
  fi
}

# Decide mode
if [[ "$MODE" == "auto" ]]; then
  # Prefer docker only if compose file exists AND docker daemon is already running.
  if [[ -f "$ROOT_DIR/docker-compose.yml" ]] && docker_running; then
    MODE="docker"
    DOCKER_ENSURE=false   # in auto mode, never try to start Docker Desktop
  else
    MODE="local"
  fi
fi

echo "Ports: API=${API_PORT}, WEB=${WEB_PORT}"
echo "Mode: ${MODE}"

stop_blockers

if [[ "$STOP_ONLY" == true ]]; then
  echo "Stopped blocking processes. Exiting (stop-only)."
  exit 0
fi

if [[ "$MODE" == "docker" ]]; then
  echo "Restarting via docker compose..."
  cd "$ROOT_DIR"
  if [[ "$DOCKER_ENSURE" == true ]]; then
    ensure_docker || exit 1
  else
    if ! docker_running; then
      echo "Docker daemon not running. Falling back to local mode (no auto-start)." >&2
      MODE="local"
    fi
  fi

  if [[ "$MODE" == "docker" ]]; then
    # Convert comma list to space list
    if [[ -n "$SERVICES" ]]; then
      IFS=',' read -r -a SVC_ARR <<< "$SERVICES"
      echo "Restarting services: ${SVC_ARR[*]}"
      # Try graceful restart of selected services
      docker compose stop "${SVC_ARR[@]}" || true
      docker compose up --build -d "${SVC_ARR[@]}"
    else
      docker compose down || true
      docker compose up --build -d
    fi

    echo "Docker services restarted: UI http://localhost:${WEB_PORT}  API http://localhost:${API_PORT}"
    echo "Docker logs (attach): docker compose logs -f ${SERVICES:-backend frontend}"
    exit 0
  fi
fi

# Local dev: start backend (uvicorn) and frontend (next dev) in background
mkdir -p "$LOG_DIR"

wait_for_url() {
  local url="$1"; local seconds="${2:-10}"
  for i in $(seq 1 "$seconds"); do
    if command -v curl >/dev/null 2>&1; then
      if curl -fsS "$url" >/dev/null 2>&1; then
        return 0
      fi
    else
      # Fallback to python stdlib if curl is unavailable
      python - <<PY >/dev/null 2>&1 || true
import sys, urllib.request
try:
    urllib.request.urlopen(sys.argv[1], timeout=1)
except Exception:
    sys.exit(1)
PY
    fi
    sleep 1
  done
  return 1
}

echo "Starting backend (uvicorn) on :${API_PORT}..."
(
  cd "$ROOT_DIR/backend"
  # Ensure venv
  NEED_PIP=0
  if [[ ! -d .venv ]]; then
    python3 -m venv .venv
    NEED_PIP=1
  fi
  # shellcheck disable=SC1091
  source .venv/bin/activate
  # Auto-detect missing deps (uvicorn/fastapi) and install if needed
  python - <<'PY' >/dev/null 2>&1 || NEED_PIP=1
try:
    import uvicorn  # noqa: F401
    import fastapi  # noqa: F401
except Exception:
    raise SystemExit(1)
PY
  if [[ "$DO_PIP" == true || "$NEED_PIP" == 1 ]]; then
    echo "Installing/Updating backend deps..."
    python -m pip install -U pip >/dev/null 2>&1 || true
    python -m pip install -r requirements.txt >/dev/null 2>&1 || true
  fi
  nohup uvicorn server.main:app --host 0.0.0.0 --port "$API_PORT" \
    >"$BACKEND_LOG" 2>&1 & echo $! >"$LOG_DIR/backend.pid"
) &

echo "Starting frontend (Next.js dev) on :${WEB_PORT}..."
(
  cd "$ROOT_DIR/frontend"
  if [[ "$DO_NPM" == true || ! -d node_modules ]]; then
    echo "Installing frontend deps..."
    npm install --no-audit --no-fund >/dev/null 2>&1 || true
  fi
  # Expose API base to Next dev
  NEXT_PUBLIC_API_BASE="http://localhost:${API_PORT}" nohup npm run dev -- -p "$WEB_PORT" \
    >"$FRONTEND_LOG" 2>&1 & echo $! >"$LOG_DIR/frontend.pid"
) &

sleep 1
echo "Started. Logs:"
echo "  Backend:  $BACKEND_LOG"
echo "  Frontend: $FRONTEND_LOG"
# file:// links (may be clickable in some terminals)
echo "  Backend (URI):  file://$BACKEND_LOG"
echo "  Frontend (URI): file://$FRONTEND_LOG"
echo "Open UI:    http://localhost:${WEB_PORT}"
echo "API health: http://localhost:${API_PORT}/api/health"

# Quick health probe for backend; print diagnostics if not up yet
if ! wait_for_url "http://localhost:${API_PORT}/api/health" 12; then
  echo "WARN: Backend not responding on :${API_PORT}. Recent backend logs:" >&2
  if [[ -f "$BACKEND_LOG" ]]; then
    tail -n 80 "$BACKEND_LOG" >&2 || true
  else
    echo "No backend log file found at $BACKEND_LOG" >&2
  fi
  echo "Hint: first run may require deps — re-run with: ./scripts/restart.sh --local --pip --npm" >&2
fi
