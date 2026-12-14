#!/bin/zsh
set -e
cd "${0:A:h}"
export PATH="$HOME/.local/bin:/opt/homebrew/bin:$PATH"
export NEXT_TELEMETRY_DISABLED=1
backend=""
frontend=""
cleanup(){
  if [[ -n "$frontend" ]]; then kill "$frontend" 2>/dev/null || true; fi
  if [[ -n "$backend" ]]; then kill "$backend" 2>/dev/null || true; fi
}
trap cleanup EXIT
trap 'exit 0' INT TERM
ready(){ curl -fsS --max-time 2 "$1" >/dev/null 2>&1; }
if ! ready http://127.0.0.1:8766/mode; then
  .venv/bin/python server.py --ai --headless &
  backend=$!
fi
cd frontend
if ! ready http://127.0.0.1:3000/; then
  [[ -d node_modules ]] || npm ci
  [[ -f .next/BUILD_ID ]] || npm run build
  node node_modules/next/dist/bin/next start -H 127.0.0.1 -p 3000 &
  frontend=$!
fi
for i in {1..40}; do
  if ready http://127.0.0.1:3000/api/mode; then
    open http://127.0.0.1:3000/
    echo 'VoxDesk is ready. Keep this window open while using the app.'
    wait
    exit 0
  fi
  sleep 1
done
echo 'Startup failed. Check the logs above and ports 3000 and 8766.'
exit 1
