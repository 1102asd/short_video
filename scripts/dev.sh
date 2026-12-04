#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CONDA_BIN="$(conda info --base)/envs/short_video/bin"
HOST="${SHORT_VIDEO_HOST:-0.0.0.0}"
BACKEND_PORT="${SHORT_VIDEO_BACKEND_PORT:-8000}"
FRONTEND_PORT="${SHORT_VIDEO_FRONTEND_PORT:-5173}"
BACKEND_URL="http://127.0.0.1:${BACKEND_PORT}"

if [[ ! -x "$CONDA_BIN/uvicorn" ]]; then
  echo "缺少 short_video Conda 环境。先运行：conda env create -f environment.yml" >&2
  exit 1
fi

backend_pid=""
frontend_pid=""

cleanup() {
  [[ -n "$frontend_pid" ]] && kill "$frontend_pid" 2>/dev/null || true
  [[ -n "$backend_pid" ]] && kill "$backend_pid" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

cd "$ROOT/backend"
SHORT_VIDEO_STORAGE="$ROOT/storage" "$CONDA_BIN/uvicorn" app.main:app \
  --host "$HOST" --port "$BACKEND_PORT" &
backend_pid=$!

cd "$ROOT/frontend"
SHORT_VIDEO_BACKEND_URL="$BACKEND_URL" \
  "$ROOT/frontend/node_modules/.bin/vite" \
  --host "$HOST" --port "$FRONTEND_PORT" --strictPort &
frontend_pid=$!

echo "幕间创作台：http://127.0.0.1:${FRONTEND_PORT}"
echo "API 文档：http://127.0.0.1:${BACKEND_PORT}/docs"
if [[ "$HOST" == "0.0.0.0" ]]; then
  LAN_IP="$(hostname -I 2>/dev/null | awk '{print $1}')"
  if [[ -n "$LAN_IP" ]]; then
    echo "局域网访问：http://${LAN_IP}:${FRONTEND_PORT}"
  else
    echo "局域网访问：http://<本机IP>:${FRONTEND_PORT}"
  fi
fi

wait
