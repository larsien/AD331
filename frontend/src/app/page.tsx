"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { AlertTriangle, Eye, EyeOff, ScanSearch } from "lucide-react";
import GroundingCanvas from "@/components/GroundingCanvas";
import MediaUploader from "@/components/MediaUploader";
import StreamingConsole from "@/components/StreamingConsole";
import { analyzeMultimodal } from "@/lib/sse_client";
import type { GroundedBox, StreamStatus, Timings } from "@/lib/types";
import { cn } from "@/lib/utils";

const DEFAULT_QUERY =
  "Highlight the cracked support beam on the upper left, identify any water leakage marks near the conduit, and rate the structural severity.";

export default function Home() {
  const [imageFile, setImageFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [audioBlob, setAudioBlob] = useState<Blob | null>(null);
  const [query, setQuery] = useState(DEFAULT_QUERY);
  const [boxes, setBoxes] = useState<GroundedBox[]>([]);
  const [text, setText] = useState("");
  const [transcription, setTranscription] = useState("");
  const [timings, setTimings] = useState<Timings>({ audioMs: null, ttftMs: null, totalMs: null });
  const [mode, setMode] = useState<string | null>(null);
  const [providerModel, setProviderModel] = useState<string | null>(null);
  const [status, setStatus] = useState<StreamStatus>("idle");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [showBoxes, setShowBoxes] = useState(true);
  const [selectedIndex, setSelectedIndex] = useState<number | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => () => {
    abortRef.current?.abort();
    if (previewUrl) URL.revokeObjectURL(previewUrl);
  }, [previewUrl]);

  const handleImage = useCallback((file: File) => {
    setPreviewUrl((prev) => {
      if (prev) URL.revokeObjectURL(prev);
      return URL.createObjectURL(file);
    });
    setImageFile(file);
    setBoxes([]);
    setText("");
    setSelectedIndex(null);
  }, []);

  const clearImage = useCallback(() => {
    setPreviewUrl((prev) => {
      if (prev) URL.revokeObjectURL(prev);
      return null;
    });
    setImageFile(null);
    setBoxes([]);
    setText("");
    setSelectedIndex(null);
  }, []);

  const handleStop = useCallback(() => {
    abortRef.current?.abort();
    setStatus((prev) => (prev === "streaming" ? "idle" : prev));
  }, []);

  const handleAnalyze = useCallback(async () => {
    if (!imageFile) return;
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setStatus("streaming");
    setErrorMsg(null);
    setText("");
    setBoxes([]);
    setTranscription("");
    setTimings({ audioMs: null, ttftMs: null, totalMs: null });
    setMode(null);
    setProviderModel(null);
    setSelectedIndex(null);
    try {
      await analyzeMultimodal(
        { image: imageFile, audio: audioBlob, query },
        {
          onMeta: (meta) => {
            setTranscription(meta.text);
            setMode(meta.mode);
            setProviderModel(meta.model ? `${meta.provider ?? ""} · ${meta.model}` : meta.provider ?? null);
            setTimings((t) => ({ ...t, audioMs: meta.audio_ms }));
          },
          onText: (event) => setText((prev) => prev + event.delta),
          onBox: (box) =>
            setBoxes((prev) => [...prev, { label: box.label, box_2d: box.box_2d, severity: box.severity }]),
          onDone: (done) => {
            setMode(done.mode);
            setProviderModel(done.model ? `${done.provider ?? ""} · ${done.model}` : done.provider ?? null);
            setTimings({ audioMs: done.audio_ms, ttftMs: done.ttft_ms, totalMs: done.total_ms });
            setStatus("done");
          },
          onError: (message) => {
            setErrorMsg(message);
            setStatus("error");
          },
        },
        controller.signal,
      );
      setStatus((prev) => (prev === "streaming" ? "done" : prev));
    } catch (err) {
      if (controller.signal.aborted) return;
      setErrorMsg(err instanceof Error ? err.message : "network error — is the backend on :8000?");
      setStatus("error");
    }
  }, [imageFile, audioBlob, query]);

  return (
    <main className="mx-auto max-w-[1440px] px-4 py-6 sm:px-6">
      <header className="mb-5 flex flex-wrap items-center gap-3">
        <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-zinc-900 text-white">
          <ScanSearch className="h-6 w-6" />
        </div>
        <div className="min-w-0">
          <h1 className="text-xl font-bold tracking-tight text-zinc-900">
            Multimodal Grounding Inspector
          </h1>
          <p className="text-sm text-zinc-500">
            Field inspection &amp; damage assessment — voice + photo in, streaming analysis with grounded boxes out.
          </p>
        </div>
        <span
          className={cn(
            "ml-auto rounded-full px-3 py-1 text-xs font-bold tracking-wide",
            mode === "live"
              ? "bg-emerald-100 text-emerald-700"
              : mode === "mock"
                ? "bg-amber-100 text-amber-800"
                : "bg-zinc-200 text-zinc-600",
          )}
        >
          {mode === "live"
            ? `LIVE · ${providerModel ?? "provider"}`
            : mode === "mock"
              ? "MOCK MODE"
              : "NOT RUN YET"}
        </span>
      </header>

      {errorMsg && (
        <div className="mb-4 flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm font-medium text-red-700">
          <AlertTriangle className="h-4 w-4 shrink-0" /> {errorMsg}
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-[1fr_420px]">
        <section className="space-y-4">
          <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-card">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-sm font-semibold text-zinc-800">Grounding canvas</h2>
              <button
                type="button"
                onClick={() => setShowBoxes((v) => !v)}
                className={cn(
                  "inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold transition-colors",
                  showBoxes ? "bg-zinc-900 text-white" : "bg-zinc-100 text-zinc-600 hover:bg-zinc-200",
                )}
              >
                {showBoxes ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
                Boxes {showBoxes ? "on" : "off"}
              </button>
            </div>
            <GroundingCanvas
              imageUrl={previewUrl}
              boxes={boxes}
              showBoxes={showBoxes}
              selectedIndex={selectedIndex}
              onSelect={setSelectedIndex}
            />
            <p className="mt-2 text-right font-mono text-[11px] text-zinc-400">
              {boxes.length} box{boxes.length === 1 ? "" : "es"} · [ymin, xmin, ymax, xmax] @ [0,1000]
            </p>
          </div>

          <div className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-card">
            <MediaUploader
              hasImage={imageFile !== null}
              imageName={imageFile?.name ?? null}
              query={query}
              onQueryChange={setQuery}
              onImage={handleImage}
              onClearImage={clearImage}
              onAudio={setAudioBlob}
              onAnalyze={() => void handleAnalyze()}
              onStop={handleStop}
              status={status}
            />
          </div>
        </section>

        <StreamingConsole
          text={text}
          transcription={transcription}
          timings={timings}
          status={status}
          mode={mode ? (providerModel ? `${mode} · ${providerModel}` : mode) : null}
        />
      </div>

      <footer className="mt-5 text-center text-xs text-zinc-400">
        Backend :8000 (FastAPI SSE) · Frontend :3000 (Next.js) · Live: VLM_PROVIDER=openai-compatible + VLM_MODEL=meta/muse-ember-1.1:free (OpenRouter) · STT: local faster-whisper
      </footer>
    </main>
  );
}
