# VoxDesk frontend

Double-click start-ai.command in the parent directory for the production dashboard. The launch script reuses active services and opens http://127.0.0.1:3000.

For development, stop the production frontend first. Start the Python backend from the parent directory with `.venv/bin/python server.py --ai --headless`. In frontend run `npm ci` then `npm run dev`. Use `npm run typecheck` and `npm run build` after editing. Stop the development server before running a production build.

- app/page.tsx owns the typed chat state, settings and confirmations.
- app/client.ts handles LiveKit, microphone cleanup and audio timing.
- app/panels.tsx renders the artwork, metrics and JSON export.
- app/api/[endpoint]/route.ts forwards mode, chat and call requests to the loopback Python service. No provider keys are needed in the frontend.
- app/globals.css imports Tailwind CSS and contains theme styles.

The local Python backend reads the parent .env and handles model calls, tools and SQLite. Voice media uses LiveKit directly on loopback port 7880. This setup is for a single local user. The legacy interface remains on 8766.
