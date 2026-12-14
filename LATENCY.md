# Measuring voice response time

Open http://127.0.0.1:8766 and start a voice call. Ask “Please track order 1042.” Expand Voice response. End the call, turn off Direct lookup and repeat. Expand the panel to export timings as JSON. It contains durations and route labels only. A page reload clears the history. Each tab pools all measured routes, so filter exported results by route before comparing.

## How to read one turn

- call.js samples audio levels every 10 ms in the foreground browser. Voice response estimates the interval between last detected microphone activity and first incoming reply sound. A background tab, noise, echo, a quiet voice or an interruption can distort the estimate. The measurement stops at decoded audio, before physical speaker output. Incomplete samples are excluded. This is not an error-rate metric.
- voice.py records Silero's detected silence and times Groq transcription and macOS synthesis. Server processing starts when the detector declares the turn complete and ends with the first audio frame queued. It includes the backend stages, so don't add it to their sum. It excludes the initial pause and later browser buffering.
- latency.py uses perf_counter and ContextVar so concurrent turns have separate measurements even when work moves to a thread.
- server.py times routing and the SQLite order read. Only explicit, single-order English tracking requests can bypass the routing LLM. Every direct lookup reads current SQLite data. The transcription API still runs. Other tools, follow-ups, policy queries and writes keep normal routing and confirmation behavior.
- rag.py measures search and the answer-generation API call separately. The first search can include model loading. 
- Median is the middle observation. P95 uses nearest rank and appears after 20 observations. More samples are needed for reliable tail-latency comparisons.

## Local benchmark, 14 December 2026

Synthetic English speech in headless Chrome on the development Mac, three fresh calls per configuration, identical recording, one question per call. The independent browser probe used a 512-sample analyser and a 0.012 peak threshold. No order changes were made.

| Configuration | Browser gap in ms | Median |
|---|---|---|
| Original | 3520, 2479, 2996 | 2996 |
| Direct order lookup | 2881, 2206, 2028 | 2206 |

Observed difference 790 ms (26.4%). A separate control with routing enabled measured 2980 ms, including 782 ms of tool selection. One Hindi refund question measured 3981 ms, including 141 ms of search, 567 ms of answer generation and 1735 ms of synthesis. These runs reflect network and warm-up variation. They do not establish a production improvement or a P95.

## Repeating the synthetic test

With the app running, install playwright-core in a separate Node test directory with Chrome available. Copy benchmark.cjs there. Create input.wav in the same directory with the following macOS commands. Run each configuration from that directory. Each run sends three fictional speech turns to Groq.

    say -v Rishi -o order.wav --file-format=WAVE --data-format=LEI16@24000 'Please track order one zero four two.'
    ffmpeg -i order.wav -af 'adelay=4500,apad=pad_dur=18' -ar 48000 input.wav
    node benchmark.cjs --normal
    node benchmark.cjs

The normal setting uses the current instrumented router. The original baseline above was recorded before instrumentation.
