#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CONDA_BIN="$(conda info --base)/envs/short_video/bin"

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
  --host 127.0.0.1 --port 8000 &
backend_pid=$!

cd "$ROOT/frontend"
npm run dev &
frontend_pid=$!

echo "幕间创作台：http://127.0.0.1:5173"
echo "API 文档：http://127.0.0.1:8000/docs"

wait
