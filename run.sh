#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

if command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="python3"
elif command -v python >/dev/null 2>&1; then
  PYTHON_BIN="python"
else
  echo "Python 3 tidak ditemukan. Install Python 3.10+ dulu." >&2
  exit 1
fi

VENV_DIR=".venv"
if [ ! -d "$VENV_DIR" ]; then
  "$PYTHON_BIN" -m venv "$VENV_DIR"
fi

# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate" 2>/dev/null || source "$VENV_DIR/Scripts/activate"

python -m pip install --upgrade pip >/dev/null
python -m pip install -r requirements.txt

if [ ! -d "$VENV_DIR/.playwright-installed" ]; then
  python -m playwright install chromium
  mkdir -p "$VENV_DIR/.playwright-installed"
fi

if [ "$#" -eq 0 ]; then
  echo "Usage:"
  echo "  ./run.sh scrape --url 'https://www.tiktok.com/@user/video/123' --max-comments 100"
  echo "  ./run.sh batch --input examples/urls.txt --output-dir output/videos"
  echo "  ./run.sh web --host 127.0.0.1 --port 5000"
  echo "  ./run.sh restart-server --host 127.0.0.1 --port 5001"
  exit 0
fi

if [ "$1" = "restart-server" ]; then
  shift
  SERVER_HOST="127.0.0.1"
  SERVER_PORT="5001"
  WEB_ARGS=()

  while [ "$#" -gt 0 ]; do
    case "$1" in
      --host)
        SERVER_HOST="${2:-$SERVER_HOST}"
        shift 2
        ;;
      --host=*)
        SERVER_HOST="${1#--host=}"
        shift
        ;;
      --port)
        SERVER_PORT="${2:-$SERVER_PORT}"
        shift 2
        ;;
      --port=*)
        SERVER_PORT="${1#--port=}"
        shift
        ;;
      *)
        WEB_ARGS+=("$1")
        shift
        ;;
    esac
  done

  echo "Restart server Flask di http://${SERVER_HOST}:${SERVER_PORT}"
  if command -v lsof >/dev/null 2>&1; then
    PIDS="$(lsof -ti tcp:"$SERVER_PORT" || true)"
    if [ -n "$PIDS" ]; then
      echo "Menghentikan proses di port ${SERVER_PORT}: ${PIDS}"
      # shellcheck disable=SC2086
      kill $PIDS 2>/dev/null || true
      sleep 1
    fi
  elif command -v fuser >/dev/null 2>&1; then
    fuser -k "${SERVER_PORT}/tcp" >/dev/null 2>&1 || true
    sleep 1
  else
    echo "Tidak menemukan lsof/fuser; lewati stop otomatis port ${SERVER_PORT}."
  fi

  exec python -m tiktok_comment_scraper web --host "$SERVER_HOST" --port "$SERVER_PORT" "${WEB_ARGS[@]}"
fi

python -m tiktok_comment_scraper "$@"
