# FastAPI and voice services

Start with start-ai.command or use `.venv/bin/python server.py --ai --headless`. For the API alone you can also run `.venv/bin/uvicorn backend.main:create_app --factory --host 127.0.0.1 --port 8766`. Keep one worker while confirmation tokens live in memory.

- Dashboard at http://127.0.0.1:3000
- FastAPI docs at http://127.0.0.1:8766/docs
- Provider configuration at http://127.0.0.1:8766/health (presence checks only)
- Run tests with `.venv/bin/python -m unittest test_api test_llm test_rag test_latency`.

## Enable providers

Edit the root .env privately, leaving GROQ_API_KEY in place. Restart the Python process after changes. Do not put these values in frontend variables or commit them.

1. Add LIVEKIT_URL (the wss:// project URL), LIVEKIT_API_KEY and LIVEKIT_API_SECRET from the same LiveKit Cloud project. All blank selects local LiveKit. Partial settings block new calls so a configuration error is visible.
2. Add SARVAM_API_KEY for Bulbul v4 Flash speech synthesis. Blank selects macOS say. The two choices are independent. The dashboard's text read-aloud checkbox still uses browser speech.
3. Check /health for cloud and sarvam. Test one fictional order and a Hindi refund question. Check the transcript, incoming sound and citations. A configured provider can still reject an invalid credential or an over-quota request.
4. To revert, clear the corresponding entries and restart.

Cloud calls are limited to three minutes per room. LiveKit Cloud receives room media and data, Groq receives user audio and prompts, and Sarvam receives reply text. Use fictional data only. No public hosting is enabled. Existing local HTTP origin restrictions, SQLite storage, in-process voice participant and single demo customer remain. Before public use, isolate guest sessions, protect backend access, limit usage and configure real HTTPS origins.

## Trace a request

Next.js forwards /api/chat to FastAPI /chat. Pydantic validates the message, language and order fields. FastAPI runs synchronous chat work in a thread pool. For /call, FastAPI awaits the LiveKit agent on its event loop. Python signs separate room tokens and sends the browser only its own token and URL. After each speech turn the same answer function handles tools and policy retrieval. Sarvam returns base64 WAV. The adapter checks 24 kHz mono 16-bit PCM before publishing frames over LiveKit.
