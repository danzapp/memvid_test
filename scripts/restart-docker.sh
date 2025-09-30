#!/usr/bin/env bash
set -euo pipefail

# Docker restart helper for Memvid demo
# - Kills any processes bound to API/WEB ports
# - Starts/restarts services via Docker Compose
# - Includes health checks and log monitoring
#
# Usage examples:
#   bash scripts/restart-docker.sh           # standard restart
#   bash scripts/restart-docker.sh --build   # force rebuild containers
#   bash scripts/restart-docker.sh --stop    # only stop services
#   bash scripts/restart-docker.sh --logs    # show logs after start

API_PORT=9000
WEB_PORT=4000
STOP_ONLY=false
FORCE_BUILD=false
SHOW_LOGS=false
DETACHED=true
NO_AUTO_DOCKER=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    --build)   FORCE_BUILD=true; shift ;;
    --stop)    STOP_ONLY=true; shift ;;
    --logs)    SHOW_LOGS=true; DETACHED=false; shift ;;
    --follow)  SHOW_LOGS=true; DETACHED=false; shift ;;
    --no-auto-docker) NO_AUTO_DOCKER=true; shift ;;
    --ports)
      API_PORT="${2:-9000}"
      WEB_PORT="${3:-4000}"
      shift 3 ;;
    --help|-h)
      echo "Usage: $0 [OPTIONS]"
      echo "Options:"
      echo "  --build    Force rebuild Docker containers"
      echo "  --stop     Only stop services, don't restart"
      echo "  --logs     Show logs after starting (non-detached mode)"
      echo "  --follow   Alias for --logs"
      echo "  --no-auto-docker  Don't auto-start Docker Desktop"
      echo "  --ports API_PORT WEB_PORT   Override default ports (9000 4000)"
      echo "  --help     Show this help"
      exit 0
      ;;
    *) echo "Unknown arg: $1. Use --help for usage."; exit 1 ;;
  esac
done

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

log_info() { echo -e "${BLUE}ℹ${NC} $*"; }
log_success() { echo -e "${GREEN}✅${NC} $*"; }
log_warning() { echo -e "${YELLOW}⚠️${NC} $*"; }
log_error() { echo -e "${RED}❌${NC} $*"; }

kill_port() {
  local port="$1"
  if command -v lsof >/dev/null 2>&1; then
    local pids
    pids=$(lsof -ti tcp:"$port" 2>/dev/null || true)
    if [[ -n "${pids}" ]]; then
      log_warning "Killing processes on port ${port}: ${pids}"
      # shellcheck disable=SC2086
      kill -9 ${pids} || true
      sleep 1
    else
      log_info "No process listening on port ${port}"
    fi
  else
    log_warning "lsof not available; skipping kill for port ${port}"
  fi
}

stop_blocking_processes() {
  log_info "Stopping any processes on ports ${API_PORT} and ${WEB_PORT}..."
  kill_port "$API_PORT"
  kill_port "$WEB_PORT"
}

check_docker_installation() {
  # Check if Docker Desktop app exists on macOS
  if [[ "$(uname -s)" == "Darwin" ]]; then
    if [[ ! -d "/Applications/Docker.app" ]]; then
      log_error "Docker Desktop not found in /Applications/"
      log_error "Please install Docker Desktop from: https://www.docker.com/products/docker-desktop"
      exit 1
    fi
  fi
}

check_docker() {
  if ! command -v docker >/dev/null 2>&1; then
    log_error "Docker not found. Please install Docker Desktop."
    exit 1
  fi
  
  if ! command -v docker-compose >/dev/null 2>&1; then
    log_error "docker-compose not found. Please install Docker Compose."
    exit 1
  fi
  
  # Check if Docker daemon is running
  if ! docker info >/dev/null 2>&1; then
    if [[ "$NO_AUTO_DOCKER" == true ]]; then
      log_error "Docker daemon not running. Please start Docker Desktop manually."
      exit 1
    fi
    
    log_warning "Docker daemon not running. Attempting to start Docker Desktop..."
    
    # Try to start Docker Desktop on macOS
    if [[ "$(uname -s)" == "Darwin" ]]; then
      if ! pgrep -x "Docker Desktop" >/dev/null; then
        log_info "Starting Docker Desktop..."
        open -a Docker
      else
        log_info "Docker Desktop is running but daemon not ready..."
      fi
      
      # Wait for Docker daemon to be ready (up to 90 seconds)
      log_info "Waiting for Docker daemon to start..."
      local count=0
      while [[ $count -lt 90 ]]; do
        if docker info >/dev/null 2>&1; then
          log_success "Docker daemon is now ready!"
          return 0
        fi
        
        # Show progress every 10 seconds
        if [[ $((count % 10)) -eq 0 ]] && [[ $count -gt 0 ]]; then
          log_info "Still waiting for Docker... (${count}s elapsed)"
        fi
        
        sleep 1
        ((count++))
      done

      # Tentativo di riavvio automatico di Docker Desktop su macOS se il daemon non diventa pronto
      log_warning "Docker daemon non pronto dopo l'attesa iniziale, riavvio Docker Desktop..."
      if [[ "$(uname -s)" == "Darwin" ]] && pgrep -x "Docker Desktop" >/dev/null; then
        # Chiudi l'app Docker Desktop
        osascript -e 'tell application "Docker Desktop" to quit'
        sleep 5
        # Riapri Docker Desktop
        open -a Docker
        # Nuova attesa per il daemon (fino a 60 secondi)
        local restart_count=0
        while [[ $restart_count -lt 60 ]]; do
          if docker info >/dev/null 2>&1; then
            log_success "Docker daemon pronto dopo il riavvio!"
            return 0
          fi
          sleep 1
          ((restart_count++))
        done
        log_error "Docker daemon ancora non pronto dopo il riavvio automatico."
      fi
      
      log_error "Docker daemon did not start within 90 seconds."
      log_error "Please check Docker Desktop manually and try again."
      exit 1
    else
      log_error "Automatic Docker start only supported on macOS."
      log_error "Please start Docker manually and try again."
      exit 1
    fi
  else
    log_success "Docker daemon is running"
  fi
}

check_env_file() {
  if [[ ! -f .env ]]; then
    log_warning ".env file not found. Creating default..."
    cat > .env << 'EOF'
# API Keys per i provider LLM
GOOGLE_API_KEY=your_google_api_key_here
OPENAI_API_KEY=your_openai_api_key_here
ANTHROPIC_API_KEY=your_anthropic_api_key_here

# Opzionale: per ridurre i log verbose
GRPC_VERBOSITY=ERROR
GRPC_PYTHON_LOG_LEVEL=ERROR
EOF
    log_warning "Please edit .env with your API keys"
  fi
}

wait_for_service() {
  local url="$1"
  local timeout="${2:-30}"
  local count=0
  
  log_info "Waiting for service at $url..."
  while [[ $count -lt $timeout ]]; do
    if curl -s -f "$url" >/dev/null 2>&1; then
      return 0
    fi
    sleep 1
    ((count++))
  done
  return 1
}

# Main execution
log_info "🐳 MemVid Docker Restart Script"
echo

# Stop blocking processes first
stop_blocking_processes

if [[ "$STOP_ONLY" == true ]]; then
  log_info "Stopping Docker services..."
  docker-compose down
  log_success "Services stopped."
  exit 0
fi

# Check prerequisites
check_docker_installation
check_docker
check_env_file

# Stop existing services
log_info "Stopping existing Docker services..."
docker-compose down

# Build arguments
BUILD_ARGS=""
if [[ "$FORCE_BUILD" == true ]]; then
  BUILD_ARGS="--build"
  log_info "Force rebuilding containers..."
fi

# Start services
log_info "Starting Docker services..."
if [[ "$DETACHED" == true ]]; then
  docker-compose up -d $BUILD_ARGS
else
  docker-compose up $BUILD_ARGS &
  COMPOSE_PID=$!
fi

# Wait a moment for services to initialize
sleep 3

# Health checks
log_info "Performing health checks..."

# Check backend
if wait_for_service "http://localhost:${API_PORT}/api/health" 15; then
  log_success "Backend ready on http://localhost:${API_PORT}"
else
  log_error "Backend health check failed"
  log_warning "Backend logs:"
  docker-compose logs --tail=20 backend
fi

# Check frontend (just check if port responds)
if wait_for_service "http://localhost:${WEB_PORT}" 10; then
  log_success "Frontend ready on http://localhost:${WEB_PORT}"
else
  log_warning "Frontend might still be starting..."
fi

# Show status
echo
log_success "🚀 MemVid services started!"
echo
echo "📋 Services:"
echo "  🌐 Frontend: http://localhost:${WEB_PORT}"
echo "  🔧 Backend:  http://localhost:${API_PORT}"
echo "  📖 API Docs: http://localhost:${API_PORT}/docs"
echo
echo "🔍 Useful commands:"
echo "  docker-compose logs -f          # Follow all logs"
echo "  docker-compose logs -f backend  # Follow backend logs"
echo "  docker-compose logs -f frontend # Follow frontend logs"
echo "  docker-compose ps               # Show container status"
echo "  docker-compose down             # Stop services"
echo

# Show logs if requested
if [[ "$SHOW_LOGS" == true ]]; then
  log_info "Following logs (Ctrl+C to exit)..."
  if [[ "$DETACHED" == false ]]; then
    wait $COMPOSE_PID
  else
    docker-compose logs -f
  fi
fi