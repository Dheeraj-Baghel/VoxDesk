"use client";
import { useState, useEffect, useRef } from "react";
import {
  AudioLines,
  Phone,
  PhoneOff,
  Mic,
  ArrowUp,
  MessagesSquare,
  SlidersHorizontal,
  RotateCcw,
  Headphones,
  Keyboard,
  BookOpen,
  Volume2,
  Square,
  Check,
  ChevronDown,
} from "lucide-react";
import {
  startVoice,
  post,
  type Settings,
  type Timing,
  type Reply,
} from "./client";
import { Performance, Waves } from "./panels";
type Message = { text: string; user?: boolean; sources?: Reply["sources"] };
type Dictation = {
  lang: string;
  start(): void;
  abort(): void;
  onresult: (e: { results: { transcript: string }[][] }) => void;
  onerror: () => void;
  onend: () => void;
};
const initial: Message = {
  text: "Hi, I’m your VoxDesk assistant. I can track an order, update a delivery address or answer a policy question. How can I help?",
};
const choices = [
  ["Track 1042", "Track order 1042", Headphones],
  ["Track 2085", "Track order 2085", Keyboard],
  ["Return policy", "Can I return opened headphones?", BookOpen],
] as const;
export default function Home() {
  const [config, set] = useState<Settings>({
    order: null,
    language: "auto",
    locale: "en-IN",
    lastLanguage: "en",
    fast: true,
  });
  const [status, setStatus] = useState("Ready"),
    [connected, online] = useState(false),
    [active, live] = useState(false),
    [busy, wait] = useState(false),
    [read, speak] = useState(false);
  const [messages, log] = useState<Message[]>([initial]),
    [input, write] = useState(""),
    [detail, edit] = useState(""),
    [pending, review] = useState<Reply>(),
    [error, warn] = useState(""),
    [mode, route] = useState(""),
    [dictating, record] = useState(false);
  const [samples, save] = useState<Timing[]>([]),
    [last, measure] = useState<Timing>();
  const end = useRef<(() => void) | null>(null),
    box = useRef<HTMLDivElement>(null),
    rec = useRef<Dictation | null>(null);
  const locked = active || busy || dictating;
  useEffect(() => {
    let mounted = true;
    async function check() {
      try {
        const res = await fetch("/api/mode");
        if (mounted) online(res.ok);
      } catch {
        if (mounted) online(false);
      }
    }
    check();
    const timer = setInterval(check, 15000);
    return () => {
      mounted = false;
      clearInterval(timer);
      end.current?.();
      rec.current?.abort();
      window.speechSynthesis?.cancel();
    };
  }, []);
  useEffect(() => {
    if (box.current) box.current.scrollTop = box.current.scrollHeight;
  }, [messages, busy, active, pending]);
  function accept(r: Reply) {
    log((m) => [...m, { text: r.reply, sources: r.sources }]);
    set((c) => ({ ...c, order: r.order, lastLanguage: r.language }));
    route(r.mode);
    review(r.token ? r : undefined);
    edit("");
  }
  async function send(message: string) {
    if (locked || !message.trim()) return;
    warn("");
    wait(true);
    write("");
    window.speechSynthesis?.cancel();
    log((m) => [...m, { text: message, user: true }]);
    try {
      const result = await post<Reply>("chat", {
        ...config,
        message,
        detail,
        token: pending?.token,
      });
      accept(result);
      if (read && window.speechSynthesis) {
        const utter = new SpeechSynthesisUtterance(result.reply);
        utter.lang = result.language === "hi" ? "hi-IN" : "en-IN";
        speechSynthesis.speak(utter);
      }
    } catch {
      warn("The request failed. Check the backend and try again.");
    } finally {
      wait(false);
    }
  }
  function toggleCall() {
    if (active) {
      end.current?.();
      return;
    }
    window.speechSynthesis?.cancel();
    warn("");
    live(true);
    setStatus("Connecting…");
    end.current = startVoice(
      config,
      (p) => {
        if (p.status) setStatus(p.status);
        if (p.transcript)
          log((m) => [...m, { text: p.transcript!, user: true }]);
        if (p.result) accept(p.result);
      },
      (t) => {
        measure(t);
        if (t.ms != null) save((all) => [...all, t]);
      },
      (s) => {
        live(false);
        setStatus(s);
        end.current = null;
      },
    );
  }
  function dictate() {
    if (dictating) {
      rec.current?.abort();
      return;
    }
    const w = window as unknown as Record<string, new () => Dictation>;
    const Recognition = w.SpeechRecognition || w.webkitSpeechRecognition;
    if (!Recognition)
      return warn(
        "Dictation is unavailable here. Try Chrome or use the voice call.",
      );
    const r = (rec.current = new Recognition());
    r.lang = config.locale;
    r.onresult = (e) => write(e.results[0][0].transcript);
    r.onerror = () =>
      warn("Check microphone permissions or type your message.");
    r.onend = () => record(false);
    warn("");
    record(true);
    r.start();
  }
  return (
    <>
      <header className="border-b border-[#e8e8f2] bg-white">
        <div className="mx-auto flex h-[70px] max-w-[1232px] items-center justify-between px-5 md:px-9">
          <div className="row">
            <div className="grid size-9 place-items-center rounded-xl bg-violet text-white">
              <AudioLines size={23} />
            </div>
            <b className="text-[22px] font-extrabold tracking-[-1px]">
              VoxDesk
            </b>
            <span className="ml-4 hidden border-l border-gray-200 pl-5 font-semibold text-muted sm:block">
              Voice console
            </span>
          </div>
          <div className="row text-xs font-bold">
            <span
              className={
                "size-2 rounded-full " +
                (connected ? "bg-emerald-500" : "bg-amber-500")
              }
            />
            {connected ? "Backend online" : "Checking backend"}
            <button
              disabled={locked}
              className="pill"
              onClick={async () => {
                if (
                  !window.confirm(
                    "Reset your guest demo? This clears your chat, orders and tickets for this browser and restores the sample orders.",
                  )
                )
                  return;
                wait(true);
                try {
                  const response = await fetch("/api/reset", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: "{}",
                  });
                  if (!response.ok) throw Error();
                  window.location.reload();
                } catch {
                  warn("Reset failed. Please try again.");
                  wait(false);
                }
              }}
            >
              Reset demo
            </button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-[1232px] px-4 py-6 md:px-9">
        <section className="hero relative overflow-hidden rounded-[22px] p-6 text-white md:px-9 md:py-7">
          <Waves />
          <div className="relative">
            <div
              className="row text-xs font-bold tracking-wide text-[#d7d2ff]"
              role="status"
            >
              <span
                className={
                  "size-2 rounded-full " +
                  (active ? "bg-orange-300" : "bg-teal-300")
                }
              />
              {status}
            </div>
            <h1 className="mt-1 mb-5 text-3xl font-bold tracking-[-1.2px] md:text-[36px]">
              Voice assistant
            </h1>
            <button
              id="call"
              disabled={
                busy || dictating || (!!pending && !active) || !connected
              }
              onClick={toggleCall}
              className={
                "row rounded-xl px-5 py-3 text-sm font-extrabold shadow-lg " +
                (active
                  ? "bg-red-500 text-white"
                  : "bg-white text-ink hover:bg-indigo-50")
              }
            >
              {active ? <PhoneOff size={17} /> : <Phone size={17} />}{" "}
              {active ? "End call" : "Start voice call"}
            </button>
          </div>
          <span className="absolute right-6 bottom-5 hidden text-xs text-white/80 sm:block">
            LiveKit · WebRTC
          </span>
        </section>
        <div className="mt-5 grid items-start gap-5 lg:grid-cols-[1fr_360px]">
          <section className="card min-w-0 overflow-hidden">
            <div className="row justify-between border-b border-gray-100 px-5 py-4">
              <h2 className="title">
                <MessagesSquare className="text-violet" size={20} />
                Conversation
              </h2>
              <button
                disabled={locked}
                className="row text-xs font-bold text-muted hover:text-violet"
                onClick={() => {
                  log([initial]);
                  write("");
                  edit("");
                  review(undefined);
                  set((c) => ({ ...c, order: null, lastLanguage: "en" }));
                  route("");
                  warn("");
                  setStatus("Ready");
                  window.speechSynthesis?.cancel();
                }}
              >
                <RotateCcw size={14} />
                New chat
              </button>
            </div>
            <div
              ref={box}
              id="log"
              role="log"
              className="h-[clamp(235px,32vh,470px)] overflow-y-auto px-5 py-5"
            >
              {messages.map((m, i) => (
                <div
                  key={i}
                  className={
                    "mb-4 flex items-start gap-3 " +
                    (m.user ? "justify-end" : "")
                  }
                >
                  {!m.user && (
                    <div className="grid size-8 shrink-0 place-items-center rounded-xl bg-[#eeeaff] text-violet">
                      <AudioLines size={19} />
                    </div>
                  )}
                  <div className="max-w-[85%]">
                    <span
                      className={
                        "mb-1 block text-xs font-bold text-muted " +
                        (m.user ? "text-right" : "")
                      }
                    >
                      {m.user ? "You" : "VoxDesk"}
                    </span>
                    <p
                      className={
                        "rounded-2xl px-4 py-3 leading-relaxed wrap-anywhere " +
                        (m.user
                          ? "rounded-tr-sm bg-violet text-white"
                          : "rounded-tl-sm bg-[#f4f5fa]")
                      }
                    >
                      {m.text}
                    </p>
                    {m.sources?.map((s) => (
                      <details
                        className="mt-2 rounded-xl border border-gray-200 p-3 text-xs"
                        key={s.file + s.heading}
                      >
                        <summary className="font-bold text-violet">
                          {s.file.replace(".md", "")} · {s.heading}
                        </summary>
                        {s.text}
                      </details>
                    ))}
                  </div>
                </div>
              ))}
              {busy && <span className="text-muted">Checking…</span>}
            </div>
            <div className="px-5 pb-4">
              {pending && !active ? (
                <div className="mb-3 rounded-xl bg-violet/5 p-3">
                  {pending.action !== "cancel_order" && (
                    <input
                      className="mb-2 w-full rounded-lg bg-white p-2"
                      maxLength={200}
                      value={detail}
                      onChange={(e) => edit(e.target.value)}
                      placeholder={
                        pending.action === "create_ticket"
                          ? "Describe the issue"
                          : "Enter a fictional address"
                      }
                    />
                  )}
                  <div className="row">
                    <button
                      className="pill"
                      disabled={
                        busy ||
                        (pending.action !== "cancel_order" && !detail.trim())
                      }
                      onClick={() => send("confirm")}
                    >
                      <Check size={14} />
                      Confirm
                    </button>
                    <button
                      className="pill"
                      disabled={busy}
                      onClick={() => send("decline")}
                    >
                      Decline
                    </button>
                    <small>Expires in 5 min</small>
                  </div>
                </div>
              ) : (
                <div className="mb-4 flex flex-wrap gap-2">
                  {choices.map(([name, q, Icon]) => (
                    <button
                      key={q}
                      className="pill"
                      disabled={locked}
                      onClick={() => send(q)}
                    >
                      <Icon size={14} />
                      {name}
                    </button>
                  ))}
                </div>
              )}
              <form
                className="row rounded-2xl border border-[#dcddea] bg-white p-2 focus-within:border-violet"
                onSubmit={(e) => {
                  e.preventDefault();
                  send(input);
                }}
              >
                <button
                  type="button"
                  className="p-2 text-muted"
                  disabled={active || busy || !!pending}
                  aria-label="Dictate once"
                  onClick={dictate}
                >
                  {dictating ? <Square size={19} /> : <Mic size={19} />}
                </button>
                <input
                  value={input}
                  disabled={locked || !!pending}
                  maxLength={300}
                  autoComplete="off"
                  onChange={(e) => write(e.target.value)}
                  className="min-w-0 flex-1 focus-visible:outline-none"
                  aria-label="Message"
                  placeholder={
                    active
                      ? "Voice call in progress…"
                      : dictating
                        ? "Listening…"
                        : "Type your message…"
                  }
                />
                <button
                  disabled={locked || !!pending || !input.trim()}
                  aria-label="Send"
                  className="rounded-xl bg-violet p-2.5 text-white disabled:opacity-80!"
                >
                  <ArrowUp size={18} />
                </button>
              </form>
              {error && (
                <p role="alert" className="mt-2 text-sm text-red-700">
                  {error}
                </p>
              )}
              <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
                <span>
                  {config.order
                    ? "Order #" + config.order
                    : "Fictional orders only"}
                </span>
                <span>{mode || "English · हिन्दी · Hinglish"}</span>
              </div>
            </div>
          </section>
          <aside className="grid gap-5">
            <section className="card p-5">
              <h2 className="title">
                <SlidersHorizontal size={18} className="text-violet" />
                Voice settings
              </h2>
              <div className="my-4 grid grid-cols-2 gap-3 text-xs font-semibold text-muted">
                <label>
                  Reply language
                  <select
                    disabled={locked}
                    value={config.language}
                    onChange={(e) =>
                      set({
                        ...config,
                        language: e.target.value,
                        locale: e.target.value === "hi" ? "hi-IN" : "en-IN",
                      })
                    }
                  >
                    <option value="auto">Auto</option>
                    <option value="en">English</option>
                    <option value="hi">हिन्दी</option>
                    <option value="hinglish">Hinglish</option>
                  </select>
                </label>
                <label>
                  Microphone
                  <select
                    disabled={locked}
                    value={config.locale}
                    onChange={(e) => set({ ...config, locale: e.target.value })}
                  >
                    <option value="en-IN">English (IN)</option>
                    <option value="hi-IN">हिन्दी</option>
                  </select>
                </label>
              </div>
              <div className="grid gap-3 border-t border-gray-100 pt-4 text-[13px] font-semibold">
                <label className="row justify-between">
                  Direct order lookup
                  <input
                    id="fast"
                    className="switch"
                    disabled={locked}
                    type="checkbox"
                    checked={config.fast}
                    onChange={(e) => set({ ...config, fast: e.target.checked })}
                  />
                </label>
                <div className="row">
                  <label className="row flex-1 justify-between">
                    Read chat replies aloud
                    <input
                      className="switch"
                      disabled={locked}
                      type="checkbox"
                      checked={read}
                      onChange={(e) => {
                        speak(e.target.checked);
                        window.speechSynthesis?.cancel();
                      }}
                    />
                  </label>
                  {read && (
                    <button
                      title="Stop audio"
                      onClick={() => window.speechSynthesis?.cancel()}
                    >
                      <Square size={14} />
                    </button>
                  )}
                </div>
              </div>
            </section>
            <Performance samples={samples} last={last} />
          </aside>
        </div>
        <footer className="py-5 text-xs text-muted">
          Guest data lasts 24 hours in this browser. Use fictional data. Groq
          processes voice turns, messages and relevant policy excerpts.
          Dictation uses your browser’s speech service.
        </footer>
      </main>
    </>
  );
}
