import { Activity, Download } from "lucide-react";
import type { Timing } from "./client";
export function Waves() {
  return (
    <svg
      className="art pointer-events-none absolute top-0 right-0 h-full w-[80%]"
      viewBox="0 0 900 216"
      preserveAspectRatio="none"
      aria-hidden
    >
      <defs>
        <linearGradient id="wave">
          <stop stopColor="#6946fb" stopOpacity="0" />
          <stop offset=".32" stopColor="#8869ff" />
          <stop offset=".57" stopColor="#75eaff" />
          <stop offset=".74" stopColor="#e2afff" />
          <stop offset="1" stopColor="#9264ff" />
        </linearGradient>
      </defs>
      {Array.from({ length: 54 }, (_, i) => (
        <path
          key={i}
          d={`M0 ${145 + i} C 200 ${240 - i * 4},270 ${-80 + i * 6}, 450 ${118 + i * 0.63} S 640 ${-170 + i * 7}, 905 ${135 - i * 2}`}
          stroke="url(#wave)"
          strokeWidth=".9"
          fill="none"
          opacity={0.78 - i * 0.009}
        />
      ))}
      {Array.from({ length: 29 }, (_, i) => (
        <path
          key={i}
          d={`M0 70 Q 220 ${240 - i * 4} 390 120 T 680 ${135 + i * 2} T 920 ${70 + i}`}
          stroke="url(#wave)"
          strokeWidth=".8"
          opacity=".28"
          fill="none"
        />
      ))}
    </svg>
  );
}
const names: Record<string, string> = {
  silence: "Speech pause",
  transcription: "Transcription",
  routing: "Tool selection",
  database: "Order lookup",
  retrieval: "Retrieval",
  generation: "Generation",
  synthesis: "Speech synthesis",
};
export function Performance({
  samples,
  last,
}: {
  samples: Timing[];
  last?: Timing;
}) {
  const sorted = samples.map((t) => t.ms!).sort((a, b) => a - b),
    n = sorted.length;
  const mid = n
    ? Math.round(
        (sorted[Math.floor(n / 2)] + sorted[Math.floor((n - 1) / 2)]) / 2,
      )
    : undefined;
  const stages = last?.stages || {};
  function download() {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([JSON.stringify(samples, null, 2)], {
        type: "application/json",
      }),
    );
    a.download = "voxdesk-timings.json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  return (
    <section className="card p-5">
      <div className="row justify-between">
        <h2 className="title">
          <Activity size={19} className="text-violet" />
          Performance
        </h2>
        <button
          title="Export timings"
          aria-label="Export timings"
          disabled={!n}
          onClick={download}
          className="rounded-lg border border-gray-200 p-2 hover:bg-gray-50"
        >
          <Download size={15} />
        </button>
      </div>
      <div className="my-4 grid grid-cols-3 divide-x divide-gray-200">
        {[
          ["Latest", last?.ms],
          ["Median", mid],
          ["P95", n >= 20 ? sorted[Math.ceil(n * 0.95) - 1] : undefined],
        ].map(([label, value]) => (
          <div key={label} className="pl-3 first:pl-0">
            <div className="text-xs text-muted">{label}</div>
            <b className="text-xl tracking-tight tabular-nums">
              {value ?? "—"}
            </b>{" "}
            <span className="text-xs text-muted">ms</span>
          </div>
        ))}
      </div>
      {!last ? (
        <div className="rounded-xl bg-[#f6f6fb] px-4 py-3 text-xs text-muted">
          Make a voice call to measure response time.
        </div>
      ) : (
        <>
          {Object.entries(names)
            .filter(([k]) => stages[k] != null)
            .map(([k, label]) => (
              <div
                key={k}
                className="my-2 grid grid-cols-[110px_1fr_72px] items-center gap-2 text-xs"
              >
                <span>{label}</span>
                <div className="h-1.5 rounded-full bg-gray-100">
                  <div
                    className="h-full rounded-full bg-violet"
                    style={{
                      width:
                        (100 * stages[k]) /
                          Math.max(
                            1,
                            ...Object.keys(names).map((k) => stages[k] || 0),
                          ) +
                        "%",
                    }}
                  />
                </div>
                <span className="text-right">{stages[k]} ms</span>
              </div>
            ))}
          <p className="mt-4 text-xs text-muted">
            {n} measured turns · Server {stages.server} ms
            {n < 20 ? " · P95 after 20 turns" : ""}
          </p>
        </>
      )}
    </section>
  );
}
