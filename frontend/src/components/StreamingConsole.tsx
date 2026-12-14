"use client";

import { useEffect, useRef, type ReactNode } from "react";
import { Gauge, Mic, ScrollText } from "lucide-react";
import type { StreamStatus, Timings } from "@/lib/types";
import { cn } from "@/lib/utils";

interface Props {
  text: string;
  transcription: string;
  timings: Timings;
  status: StreamStatus;
  mode: string | null;
}

const STATUS_STYLE: Record<StreamStatus, string> = {
  idle: "bg-zinc-100 text-zinc-600",
  streaming: "bg-sky-100 text-sky-700",
  done: "bg-emerald-100 text-emerald-700",
  error: "bg-red-100 text-red-700",
};

function LatencyRow({ label, ms, max, barClass }: { label: string; ms: number | null; max: number; barClass: string }) {
  const pct = ms === null ? 0 : Math.max(2, Math.round((ms / max) * 100));
  return (
    <div>
      <div className="mb-1 flex items-baseline justify-between text-xs">
        <span className="font-medium text-zinc-600">{label}</span>
        <span className="font-mono text-zinc-500">{ms === null ? "—" : `${ms} ms`}</span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-zinc-200">
        <div className={cn("h-full rounded-full transition-all duration-500", barClass)} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

function renderInline(text: string, keyPrefix: string): ReactNode[] {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, i) =>
    part.startsWith("**") && part.endsWith("**") ? (
      <strong key={`${keyPrefix}-b${i}`} className="font-semibold text-white">
        {part.slice(2, -2)}
      </strong>
    ) : (
      <span key={`${keyPrefix}-t${i}`}>{part}</span>
    ),
  );
}

function renderMarkdownLite(text: string): ReactNode[] {
  return text.split("\n").map((line, i) => {
    if (line.startsWith("## ")) {
      return (
        <p key={i} className="mb-1 mt-2 text-[15px] font-bold text-white first:mt-0">
          {renderInline(line.slice(3), `h${i}`)}
        </p>
      );
    }
    if (line.trim() === "") return <div key={i} className="h-2" />;
    return (
      <p key={i} className="leading-relaxed text-zinc-200">
        {renderInline(line, `p${i}`)}
      </p>
    );
  });
}

export default function StreamingConsole({ text, transcription, timings, status, mode }: Props) {
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = scrollRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [text]);

  const max = Math.max(timings.audioMs ?? 0, timings.ttftMs ?? 0, timings.totalMs ?? 0, 1);

  return (
    <div className="flex h-full flex-col gap-4">
      <section className="rounded-xl border border-zinc-200 bg-white p-4 shadow-card">
        <div className="mb-2 flex items-center justify-between">
          <h3 className="flex items-center gap-2 text-sm font-semibold text-zinc-800">
            <Mic className="h-4 w-4 text-zinc-500" /> Voice transcription
          </h3>
          <span className={cn("rounded-full px-2.5 py-0.5 text-[11px] font-bold uppercase tracking-wide", STATUS_STYLE[status])}>
            {status}
          </span>
        </div>
        <p className="min-h-6 text-sm leading-relaxed text-zinc-700">
          {transcription || <span className="text-zinc-400">No audio transcription yet — typed query is used as-is.</span>}
        </p>
      </section>

      <section className="flex min-h-0 flex-1 flex-col rounded-xl border border-zinc-200 bg-zinc-950 p-4 shadow-card">
        <h3 className="mb-2 flex items-center gap-2 text-sm font-semibold text-zinc-200">
          <ScrollText className="h-4 w-4 text-zinc-400" /> Live analysis
          {mode && <span className="font-mono text-[11px] font-normal text-zinc-500">mode={mode}</span>}
        </h3>
        <div ref={scrollRef} className="console-scroll min-h-[180px] flex-1 overflow-y-auto pr-1">
          {text ? (
            <div className="text-sm text-zinc-200">
              {renderMarkdownLite(text)}
              {status === "streaming" && <span className="ml-0.5 inline-block h-4 w-2 animate-pulse bg-sky-400 align-middle" />}
            </div>
          ) : (
            <p className="text-sm leading-relaxed text-zinc-500">
              Analysis tokens will stream here…
              {status === "streaming" && <span className="ml-0.5 inline-block h-4 w-2 animate-pulse bg-sky-400 align-middle" />}
            </p>
          )}
        </div>
      </section>

      <section className="rounded-xl border border-zinc-200 bg-white p-4 shadow-card">
        <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-zinc-800">
          <Gauge className="h-4 w-4 text-zinc-500" /> Latency telemetry
        </h3>
        <div className="space-y-3">
          <LatencyRow label="Audio transcription" ms={timings.audioMs} max={max} barClass="bg-sky-500" />
          <LatencyRow label="Time to first token (TTFT)" ms={timings.ttftMs} max={max} barClass="bg-violet-500" />
          <LatencyRow label="Total processing" ms={timings.totalMs} max={max} barClass="bg-emerald-500" />
        </div>
      </section>
    </div>
  );
}
