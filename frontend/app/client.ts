export type Settings = {
  order: string | null;
  language: string;
  lastLanguage: string;
  locale: string;
  fast: boolean;
};
export type Reply = {
  reply: string;
  order: string | null;
  language: string;
  mode: string;
  token?: string;
  action?: string;
  sources?: { file: string; heading: string; text: string }[];
};
export type Timing = {
  route: string;
  ms?: number;
  stages: Record<string, number>;
};
export type Packet = {
  transcript?: string;
  result?: Reply;
  status?: string;
  review?: boolean;
  metrics?: Record<string, number>;
  route?: string;
};
export async function post<T>(
  path: "chat" | "call",
  data: object,
  signal?: AbortSignal,
): Promise<T> {
  const resp = await fetch("/api/" + path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
    signal,
  });
  if (!resp.ok) throw Error("Check the VoxDesk Python server and try again.");
  return resp.json();
}
export function startVoice(
  settings: Settings,
  onPacket: (p: Packet) => void,
  onTime: (t: Timing) => void,
  onEnd: (s: string) => void,
) {
  const abort = new AbortController();
  let stopped = false;
  const cleanups: Array<() => void> = [];
  function end(status = "Ready") {
    if (stopped) return;
    stopped = true;
    abort.abort();
    for (const f of cleanups.reverse()) f();
    onEnd(status);
  }
  const audio = document.createElement("audio");
  audio.autoplay = true;
  document.body.append(audio);
  cleanups.push(() => audio.remove());
  const ctx = window.AudioContext ? new AudioContext() : null;
  if (ctx) {
    void ctx.resume();
    cleanups.push(() => void ctx.close());
  }
  let lastSound = 0,
    armed = false,
    frozen = false,
    reported = false,
    ms: number | undefined,
    timing: Timing | undefined;
  function report() {
    if (!timing || reported) return;
    onTime({ ...timing, ms });
    reported = ms !== undefined;
  }
  function watch(track: MediaStreamTrack, local: boolean) {
    if (!ctx) return;
    const source = ctx.createMediaStreamSource(new MediaStream([track]));
    const meter = ctx.createAnalyser();
    meter.fftSize = 512;
    source.connect(meter);
    const values = new Float32Array(512);
    const timer = setInterval(() => {
      meter.getFloatTimeDomainData(values);
      if (!values.some((x) => Math.abs(x) > 0.012)) return;
      if (local && !frozen) lastSound = performance.now();
      if (!local && armed && lastSound) {
        armed = false;
        ms = Math.round(performance.now() - lastSound);
        report();
      }
    }, 10);
    cleanups.push(() => clearInterval(timer));
  }
  async function connect() {
    const lk = await import("livekit-client");
    if (stopped) return;
    const room = new lk.Room();
    cleanups.push(() => void room.disconnect());
    room.on(lk.RoomEvent.TrackSubscribed, (track) => {
      if (track.kind !== "audio" || stopped) return;
      track.attach(audio);
      watch(track.mediaStreamTrack, false);
      audio.play().catch(() => {
        audio.controls = true;
      });
    });
    room.on(lk.RoomEvent.DataReceived, (bytes, participant) => {
      if (stopped || participant?.identity !== "agent") return;
      const data: Packet = JSON.parse(new TextDecoder().decode(bytes));
      if (data.status === "Hearing you…") {
        armed = false;
        frozen = false;
        reported = false;
        timing = undefined;
        ms = undefined;
      }
      if (data.status === "Transcribing…") frozen = true;
      if (data.result) armed = true;
      if (data.metrics) {
        timing = { route: data.route || "Voice", stages: data.metrics };
        report();
      }
      onPacket(data);
      if (data.review) end("Review request");
    });
    room.on(lk.RoomEvent.Disconnected, () => end("Call ended"));
    room.on(lk.RoomEvent.ParticipantDisconnected, () => end("Call ended"));
    const track = await lk.createLocalAudioTrack({
      echoCancellation: true,
      noiseSuppression: true,
      autoGainControl: true,
    });
    if (stopped) {
      track.stop();
      return;
    }
    cleanups.push(() => track.stop());
    watch(track.mediaStreamTrack, true);
    const access = await post<{ url: string; token: string }>(
      "call",
      settings,
      abort.signal,
    );
    if (stopped) return;
    await room.connect(access.url, access.token);
    if (stopped) {
      await room.disconnect();
      return;
    }
    await room.localParticipant.publishTrack(track);
  }
  connect().catch((e) =>
    end(
      e.name === "NotAllowedError"
        ? "Allow microphone access"
        : "Check microphone and LiveKit",
    ),
  );
  return end;
}
