# VoxDesk

A multilingual voice assistant for a fictional online store. Ask about an order, interrupt a spoken reply, or check a return policy and expand the supporting passage. The demo supports English, Hindi and Hinglish.

## Docker demo

With Docker running, the root `.env` configured and Supabase migrated, run `docker compose up -d --build --wait` and open [VoxDesk](http://127.0.0.1:3100). See [Docker setup](DOCKER.md) for provider settings and shutdown instructions. This version uses FastAPI, PostgreSQL, LiveKit Cloud and Sarvam.

## How the original macOS demo works

- The Next.js dashboard uses React, TypeScript and Tailwind CSS. A loopback API proxy connects to a Python backend.
- LiveKit streams microphone audio over WebRTC. Silero detects speech boundaries. Groq Whisper transcribes each completed turn, and macOS generates spoken replies.
- Simple tracking requests use a direct SQLite lookup. For other requests GPT-OSS 20B selects a tool. Changes need a single-use confirmation, with a second eligibility check inside the write transaction.
- Policy questions use local MiniLM embeddings and cosine similarity. The assistant retrieves up to three sections, generates a reply and displays the original passages.

## Run locally on macOS

Tested with Python 3.12, Node.js 26 and LiveKit Server 1.13.11. Install Homebrew, Python, Node.js and npm first. Enable Rishi and Lekha in macOS speech settings if unavailable.

1. Clone the repository and open its root folder.
2. Run the setup commands below.
3. Put your own Groq API key in the new .env file. Keep this file private. Requests count toward your Groq account limits.
4. Run ./start-ai.command and open http://127.0.0.1:3000 in Chrome. The launcher installs frontend dependencies and builds the app on first launch.

```sh
brew install livekit
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python setup_model.py
cp -n .env.example .env
```

Try “Please track order 1042”, “Can I return opened headphones?” or “रिफंड कितने दिन में मिलेगा?” Order 2085 can be edited while it is being packed. Confirmed changes persist locally. Use fictional data only. Speech segments, messages and selected policy excerpts are sent to Groq.

## Tests and measurements

Run `.venv/bin/python -m unittest test_llm test_rag test_latency` after model setup. For a local synthetic tracking query, median voice response time fell from 2,996 ms to 2,206 ms across three trials per configuration. This small comparison covers explicit tracking requests only.

[Benchmark method](LATENCY.md) · [Voice pipeline](VOICE.md) · [Policy search](RAG.md) · [Frontend setup](frontend/README.md)

This is a single-user local demo. It uses turn-based inference and macOS voices. It has no customer authentication or public deployment configuration.
