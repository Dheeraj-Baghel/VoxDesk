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

## Single-service Render demo

The root Dockerfile defaults to the cloud stage. Compose targets the backend stage separately for local development. The cloud stage runs both processes and exits if either fails. Next.js listens on Render's PORT and uses RENDER_EXTERNAL_HOSTNAME to check the public host and HTTPS origin. FastAPI listens only on loopback.

Use render.yaml as a Blueprint from the feature/fastapi-cloud-voice branch. Choose the Free plan and enter the six runtime settings above through Render's secret fields. Never upload the entire .env or supply a Render management key to the app. Keep automatic deploys off. Confirm /api/mode succeeds, then test chat and microphone input at the assigned HTTPS URL.

Idle instances sleep. In-memory calls end on restart. Public visitors can consume voice and model credits. Rate limiting is deferred, so suspend the service between demos if necessary.
