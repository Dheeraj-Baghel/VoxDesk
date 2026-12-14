#!/bin/bash
set -eu
: "${RENDER_EXTERNAL_HOSTNAME:?Missing public hostname}"
: "${DATABASE_URL:?}" "${LIVEKIT_URL:?}" "${LIVEKIT_API_KEY:?}" "${LIVEKIT_API_SECRET:?}" "${SARVAM_API_KEY:?}" "${GROQ_API_KEY:?}"
uvicorn backend.main:create_app --factory --host 127.0.0.1 --port 8766 --workers 1 --no-proxy-headers &
api=$!
env -i PATH="$PATH" NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 \
  PORT="${PORT:-10000}" RENDER_EXTERNAL_HOSTNAME="$RENDER_EXTERNAL_HOSTNAME" \
  BACKEND_URL=http://127.0.0.1:8766 node /web/server.js &
web=$!
shutdown() {
  kill "$api" "$web" 2>/dev/null || true
  wait || true
}
trap shutdown EXIT
trap 'exit 0' TERM INT
wait -n
exit 1
