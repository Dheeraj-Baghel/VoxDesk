# VoxDesk voice calls

Launch start-ai.command once and open http://127.0.0.1:8766 in Chrome. Select Mic and Reply in before starting. Use Hindi mic for Hindi speech and choose Hinglish for Romanized replies. Choose Start voice call, grant microphone permission, and wait for Listening. Try "Please track order one zero four two." Interrupt the reply with "Track order two zero eight five." End call releases the microphone. Headphones can help reduce feedback.

## Trace one turn

1. call.js requests microphone access. The server's POST /call creates a random room with scoped credentials. The browser joins as caller. The Python agent joins as agent.
2. LiveKit carries WebRTC audio in both directions. The LiveKit server runs locally on port 7880. It starts on the first call. Room signaling credentials are separate from GROQ_API_KEY.
3. In voice.py, listen() receives 16 kHz mono audio. The Silero voice activity detector identifies speech and waits for about 550 ms of silence. New speech cancels the previous response task and clears queued playback. Already submitted API calls may still finish.
4. respond() sends a completed speech segment to Groq Whisper large v3 turbo. The transcript appears after the pause. The app passes it to server.answer(), the same handler used by text chat. A previous order number and reply language carry across turns.
5. Policy questions use local retrieval and Groq generation. The text and supporting passages travel over the LiveKit data channel. Order changes require reviewing the form after the call. No spoken confirmation token is sent to the write handler.
6. synthesize() uses macOS say with Rishi or Lekha. A temporary WAV is removed after reading. The agent publishes the reply in 20 ms audio frames. Synthesis starts after a complete reply is available.

## Local setup

On macOS install livekit with Homebrew and use the Python dependencies in requirements.txt. The vendored browser SDK is livekit-client 2.26.3. The local server was tested with 1.13.11. See RAG.md for model setup. The .env file needs GROQ_API_KEY. Restart the launcher after editing configuration.

Use fictional data. Audio turns and transcripts go to Groq. A call is limited to 20 minutes. This is a local prototype. It has no persistent voice recordings or telephone integration. Voice recognition and local voices may vary by language and machine.
