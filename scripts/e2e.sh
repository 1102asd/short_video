#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CONDA_BIN="$(conda info --base)/envs/short_video/bin"
OUTPUT="$ROOT/output/playwright"
E2E_STORAGE="$(mktemp -d /tmp/mujian-e2e.XXXXXX)"
mkdir -p "$OUTPUT"

backend_pid=""
frontend_pid=""

cleanup() {
  [[ -n "$frontend_pid" ]] && kill "$frontend_pid" 2>/dev/null || true
  [[ -n "$backend_pid" ]] && kill "$backend_pid" 2>/dev/null || true
  rm -rf "$E2E_STORAGE"
}
trap cleanup EXIT INT TERM

cd "$ROOT/backend"
SHORT_VIDEO_STORAGE="$E2E_STORAGE" \
SHORT_VIDEO_SEED_DEMO=1 \
SHORT_VIDEO_ENABLE_MOCK_RESEARCH=1 \
SHORT_VIDEO_RENDER_WIDTH=360 \
SHORT_VIDEO_RENDER_HEIGHT=640 \
SHORT_VIDEO_RENDER_FPS=12 \
"$CONDA_BIN/uvicorn" app.main:app --host 127.0.0.1 --port 8000 \
  >"$OUTPUT/backend.log" 2>&1 &
backend_pid=$!

cd "$ROOT/frontend"
"$ROOT/frontend/node_modules/.bin/vite" --host 127.0.0.1 --port 5173 --strictPort \
  >"$OUTPUT/frontend.log" 2>&1 &
frontend_pid=$!

for _ in $(seq 1 80); do
  if curl -fsS http://127.0.0.1:8000/api/health >/dev/null 2>&1 \
    && curl -fsS http://127.0.0.1:5173 >/dev/null 2>&1; then
    break
  fi
  sleep 0.5
done

curl -fsS http://127.0.0.1:8000/api/health >/dev/null
curl -fsS http://127.0.0.1:5173 >/dev/null

"$CONDA_BIN/python" "$ROOT/scripts/e2e_smoke.py"
