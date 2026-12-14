# VoxDesk

**[Try the live demo](https://voxdesk-dheeraj.onrender.com)** · [Run locally](#run-locally) · [Architecture](#architecture) · [Tests](#tests)

VoxDesk is a voice and chat support agent for a fictional online store. Speak or type in English, Hindi or Hinglish to track an order, change a delivery address, open a support ticket or ask a policy question with citations.

## Try it in a minute

The free Render instance sleeps after 15 minutes of inactivity. Allow about a minute for a cold start. Wait for **Backend online**, then type a message or start a call and allow microphone access. Cloud calls last up to three minutes. Use fictional details only.

| Try saying | What to look for |
| --- | --- |
| “Please track order 1042.” | Check the shipped headphones and the order lookup time in the performance panel. |
| “Keyboard return karne ke liye kitne din hain?” | Expand the cited policy and compare the answer with the original passage. |
| “ऑर्डर 2085 का पता बदलना है।” | Provide a fictional address and review the confirmation before applying the change. |
| “Cancel order 2085.” | See how the agent checks eligibility and asks for confirmation. |
| “Open a support ticket for order 1042.” | Describe a problem to create a demo ticket. |

**New chat** clears the conversation. **Reset demo** starts a fresh workspace with the original sample orders. Open a private window to compare two independent guests.

## Architecture

```mermaid
flowchart TD
    B[Browser] -->|HTTPS| N[Next.js dashboard and API proxy]
    N -->|Private HTTP| F[FastAPI]
    B <-->|WebRTC audio| L[LiveKit Cloud]
    L <--> V[Python voice session]
    F -->|Start call| V
    V -->|Speech to text| W[Groq Whisper]
    V -->|Transcript| A[Shared support logic]
    F -->|Chat| A
    A <-->|Tool selection and answers| G[Groq GPT-OSS 20B]
    A <--> P[(Supabase PostgreSQL)]
    A <--> R[MiniLM policy search]
    V <-->|Text to speech| S[Sarvam AI]
```

### Voice and chat

- The Next.js dashboard uses React, TypeScript and Tailwind CSS. It shows transcripts, order details, policy excerpts and per-turn timing. Choose automatic or explicit reply language and an English or Hindi microphone setting.
- LiveKit carries real-time audio. Silero detects speech boundaries. Groq Whisper Large V3 Turbo transcribes completed turns. Callers can interrupt playback. Sarvam Bulbul v4 Flash converts replies to 24 kHz speech.
- Chat and voice use the same Python support logic. Explicit tracking requests can skip the LLM with **Direct order lookup**. Other requests use Groq GPT-OSS 20B to select a named tool. Python validates the request and executes database operations.

### Tools and retrieval

| Tool | Responsibility |
| --- | --- |
| `track_order` | Look up the current guest’s order and delivery status. |
| `change_address`, `cancel_order` | Check eligibility, request confirmation and recheck the order inside the write transaction. |
| `create_ticket` | Record a support issue against a demo order. |
| `search_policies` | Retrieve relevant policy sections and generate a cited answer. |
| `help_customer` | Handle greetings and explain supported actions. |

For retrieval-augmented generation (RAG), the model rewrites the question into an English search query. A local quantized MiniLM encoder embeds that query and the Markdown sections in [policies](policies/). Cosine similarity selects up to three passages above the retrieval threshold. The backend checks citation IDs and numeric claims before returning the answer. These checks cannot guarantee factual accuracy.

The SQLite embedding cache is separate from order data. It rebuilds when policy content changes or the container is replaced. See [policy search](RAG.md).

### Guest isolation and persistence

- FastAPI assigns a 24-hour anonymous session using an HttpOnly, SameSite=Strict cookie. The public HTTPS proxy adds Secure. Tabs in one browser profile share a workspace.
- The server binds chat, voice, orders, tickets and confirmations to that guest. Supabase PostgreSQL stores guest records separately from imported business data. The backend enforces ownership, and row locks protect competing writes.
- Single-use confirmations expire after five minutes. Active calls and pending confirmations live in one Python process and end on restart. See [guest sessions](GUESTS.md) and [PostgreSQL migration](POSTGRES.md).

### Measuring latency

The dashboard reports latest, median and P95 latency, with timings for speech pause, transcription, lookup or inference, and synthesis. P95 appears after 20 turns. Toggle direct lookup and repeat the same tracking request to compare paths.

In a small **local** benchmark, median response time for explicit tracking fell from 2,996 ms to 2,206 ms across three trials per configuration. This result covers one task and environment. See [benchmark methodology](LATENCY.md).

## Run locally

### Docker Compose with cloud providers

Install Docker with Compose and start the Docker engine. Clone the project and create a private configuration file.

```sh
git clone https://github.com/Dheeraj-Baghel/VoxDesk.git
cd VoxDesk
cp -n .env.example .env
```

Fill in the six settings in the root `.env`. Keep secrets out of Git and frontend variables.

| Setting | Used for |
| --- | --- |
| `GROQ_API_KEY` | Transcription, tool selection and answer generation |
| `LIVEKIT_URL` | LiveKit Cloud WebSocket URL beginning with `wss://` |
| `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET` | Server-side room credentials |
| `SARVAM_API_KEY` | Speech synthesis |
| `DATABASE_URL` | Supabase PostgreSQL session pooler URI on port 5432 |

Use a database initialized with the [business schema](migrations/001_business.sql). For existing SQLite records, follow the [verified migration guide](POSTGRES.md). FastAPI initializes the [guest tables](migrations/002_guests.sql) on startup.

```sh
docker compose config --quiet
docker compose up -d --build --wait
docker compose ps
```

Open [localhost:3100](http://127.0.0.1:3100). Compose runs Next.js and FastAPI separately and publishes only the dashboard on loopback. Run `docker compose down` to stop both. See [Docker setup](DOCKER.md).

### macOS development with SQLite

For a lighter configuration, use Python 3.12, Node.js with npm, Homebrew and a Groq key. Leave the other provider settings blank to use SQLite, a local LiveKit server and macOS voices. Enable Rishi and Lekha in macOS speech settings if needed.

```sh
brew install livekit
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python setup_model.py
cp -n .env.example .env
# Set GROQ_API_KEY in .env before launching.
./start-ai.command
```

Open [localhost:3000](http://127.0.0.1:3000). The launcher installs frontend dependencies and builds the dashboard on first use.

## Tests

After the Python and model setup above, run the local suite and frontend type check.

```sh
.venv/bin/python -m unittest test_guests test_api test_llm test_rag test_latency
cd frontend
npm ci
npm run typecheck
```

For database integration tests, use the disposable PostgreSQL setup in [POSTGRES.md](POSTGRES.md).

## Deployment and limits

The [Render configuration](render.yaml) uses one free Docker service in Singapore. [cloud.sh](cloud.sh) starts Next.js on the public port and FastAPI on loopback. The health check calls `GET /api/mode` through the proxy. Chat, call setup and reset use `POST /api/chat`, `POST /api/call` and `POST /api/reset`.

The current Render service tracks `feature/fastapi-cloud-voice` with automatic deployments disabled. Merging to main does not redeploy the service. See [Docker deployment notes](DOCKER.md).

This is an anonymous portfolio demo. It has no customer authentication or application-level rate limiting. Public use can consume provider credits. LiveKit transports audio, Groq processes speech and prompts including selected policy excerpts, and Sarvam processes reply text. Avoid personal information. Review database privileges, usage controls and [Render free tier limits](https://render.com/docs/free) before wider use.
