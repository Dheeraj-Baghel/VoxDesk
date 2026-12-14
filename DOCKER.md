# Run VoxDesk with Docker Compose

This local demo uses the existing Supabase database, LiveKit Cloud, Sarvam and Groq. Calls and messages can use provider credits. The containers do not host those services.

## First run

1. Start Docker with Compose v2 or later. On this Mac, run `colima start` if Colima is stopped.
2. In the project root, keep GROQ_API_KEY, LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET, SARVAM_API_KEY and DATABASE_URL in the untracked `.env`. Compose passes them to FastAPI at runtime. Use the existing migrated Supabase database. For an initial transfer from SQLite, follow [POSTGRES.md](POSTGRES.md) once before starting the containers.
3. Run these commands in the directory containing compose.yaml.

```sh
docker compose config --quiet
docker compose up -d --build --wait
docker compose ps
```

Open [the dashboard](http://127.0.0.1:3100). Allow microphone access for voice. The first build downloads packages and verifies the MiniLM model. Repeat the up command after code or configuration changes.

## How requests travel

Docker forwards port 3100 on your Mac to Next.js on port 3000. Next.js forwards API requests to FastAPI at http://backend:8766 on the Compose network. FastAPI uses one worker so the same process manages active voice calls. Only the dashboard port is published, on loopback. This configuration is for local use.

## Operations

- Check the proxy with `curl -fsS http://127.0.0.1:3100/api/mode`.
- Diagnose startup with `docker compose logs --tail 50`. Keep logs private. Plain `docker compose config` can print secrets.
- End calls before running `docker compose down`. This removes both containers and their temporary policy cache. Supabase data stays in place.
- Colima runs separately. Use `colima stop` only when no other containers need it.
