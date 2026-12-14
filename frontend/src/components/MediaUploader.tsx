"use client";

import { useEffect, useRef, useState } from "react";
import {
  ImagePlus,
  Mic,
  Sparkles,
  Square,
  Trash2,
  Wand2,
  X,
} from "lucide-react";
import type { StreamStatus } from "@/lib/types";
import { cn } from "@/lib/utils";

interface Props {
  hasImage: boolean;
  imageName: string | null;
  query: string;
  onQueryChange: (value: string) => void;
  onImage: (file: File) => void;
  onClearImage: () => void;
  onAudio: (blob: Blob | null) => void;
  onAnalyze: () => void;
  onStop: () => void;
  status: StreamStatus;
}

const MIME_CANDIDATES = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg"];
const BAR_HEIGHTS = [10, 18, 26, 14, 30, 22, 12, 28, 16, 24, 32, 12, 21, 27, 15, 25, 11, 29, 19, 23];

/** Synthesize a 1200×900 inspection scene aligned with the mock boxes. */
async function buildDemoImage(): Promise<File> {
  const canvas = document.createElement("canvas");
  canvas.width = 1200;
  canvas.height = 900;
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("canvas unavailable");

  const bg = ctx.createLinearGradient(0, 0, 0, 900);
  bg.addColorStop(0, "#d6cfc0");
  bg.addColorStop(1, "#9d968a");
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, 1200, 900);
  ctx.strokeStyle = "rgba(0,0,0,0.07)";
  ctx.lineWidth = 2;
  for (let x = 0; x <= 1200; x += 150) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, 900); ctx.stroke(); }
  for (let y = 0; y <= 900; y += 150) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(1200, y); ctx.stroke(); }
  ctx.fillStyle = "#8a8478";
  ctx.fillRect(0, 760, 1200, 140); // ground band

  // Support beam (upper left) — rotated steel member with a jagged crack.
  ctx.save();
  ctx.translate(280, 215);
  ctx.rotate(0.32);
  ctx.fillStyle = "#454e59";
  ctx.fillRect(-240, -52, 480, 104);
  ctx.fillStyle = "#39414b";
  ctx.fillRect(-240, -52, 480, 16);
  ctx.fillStyle = "#c8ccd1";
  for (const rx of [-200, -140, 150, 200]) {
    ctx.beginPath(); ctx.arc(rx, 0, 9, 0, Math.PI * 2); ctx.fill();
  }
  ctx.strokeStyle = "#14181d";
  ctx.lineWidth = 4;
  ctx.beginPath();
  ctx.moveTo(-90, -50);
  ctx.lineTo(-40, -12); ctx.lineTo(-78, 18); ctx.lineTo(-18, 34); ctx.lineTo(-52, 52);
  ctx.stroke();
  ctx.lineWidth = 2;
  ctx.beginPath(); ctx.moveTo(-40, -12); ctx.lineTo(24, 6); ctx.lineTo(10, 40); ctx.stroke();
  ctx.restore();

  // Conduit pipe (right) with junction box.
  ctx.fillStyle = "#6b7280";
  ctx.fillRect(812, 0, 64, 900);
  ctx.fillStyle = "#7d8590";
  ctx.fillRect(812, 0, 16, 900);
  ctx.fillStyle = "#4b5563";
  for (const by of [140, 320, 500]) ctx.fillRect(800, by, 88, 22);
  ctx.fillStyle = "#374151";
  ctx.fillRect(776, 250, 136, 104);
  ctx.fillStyle = "#9ca3af";
  ctx.fillRect(786, 260, 116, 30);

  // Water stain + drips around the conduit (mock box region).
  ctx.fillStyle = "rgba(122,84,40,0.55)";
  ctx.beginPath(); ctx.ellipse(900, 560, 205, 92, 0.12, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = "rgba(90,60,28,0.5)";
  ctx.beginPath(); ctx.ellipse(860, 600, 130, 55, -0.1, 0, Math.PI * 2); ctx.fill();
  ctx.strokeStyle = "rgba(90,60,28,0.65)";
  ctx.lineWidth = 5;
  for (const dx of [790, 845, 905, 960]) {
    ctx.beginPath(); ctx.moveTo(dx, 610); ctx.lineTo(dx - 8, 720); ctx.stroke();
  }
  ctx.fillStyle = "rgba(60,40,18,0.85)";
  ctx.font = "700 22px sans-serif";
  ctx.fillText("B-04", 150, 430);

  const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.9));
  if (!blob) throw new Error("demo image export failed");
  return new File([blob], "demo-inspection.jpg", { type: "image/jpeg" });
}

function formatSeconds(total: number): string {
  const m = Math.floor(total / 60);
  const s = total % 60;
  return `${m}:${String(s).padStart(2, "0")}`;
}

export default function MediaUploader(props: Props) {
  const { hasImage, imageName, query, onQueryChange, onImage, onClearImage, onAudio, onAnalyze, onStop, status } = props;
  const fileRef = useRef<HTMLInputElement>(null);
  const [dragActive, setDragActive] = useState(false);
  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<number | undefined>(undefined);

  useEffect(() => () => {
    if (timerRef.current) window.clearInterval(timerRef.current);
    streamRef.current?.getTracks().forEach((t) => t.stop());
    if (audioUrl) URL.revokeObjectURL(audioUrl);
  }, [audioUrl]);

  const streaming = status === "streaming";

  function acceptFile(file: File | undefined) {
    if (!file || !file.type.startsWith("image/")) return;
    onImage(file);
  }

  async function startRecording() {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mime = MIME_CANDIDATES.find((m) => MediaRecorder.isTypeSupported(m)) ?? "";
      const recorder = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
      chunksRef.current = [];
      recorder.ondataavailable = (e) => { if (e.data.size > 0) chunksRef.current.push(e.data); };
      recorder.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || "audio/webm" });
        onAudio(blob);
        setAudioUrl((prev) => {
          if (prev) URL.revokeObjectURL(prev);
          return URL.createObjectURL(blob);
        });
      };
      recorderRef.current = recorder;
      streamRef.current = stream;
      recorder.start(250);
      setSeconds(0);
      setRecording(true);
      timerRef.current = window.setInterval(() => setSeconds((s) => s + 1), 1000);
    } catch {
      // mic permission denied — typing fallback remains available
    }
  }

  function stopRecording() {
    if (timerRef.current) window.clearInterval(timerRef.current);
    recorderRef.current?.stop();
    setRecording(false);
  }

  function clearAudio() {
    onAudio(null);
    setAudioUrl((prev) => {
      if (prev) URL.revokeObjectURL(prev);
      return null;
    });
  }

  return (
    <div className="space-y-3">
      <div
        role="button"
        tabIndex={0}
        onClick={() => fileRef.current?.click()}
        onKeyDown={(e) => { if (e.key === "Enter") fileRef.current?.click(); }}
        onDragOver={(e) => { e.preventDefault(); setDragActive(true); }}
        onDragLeave={() => setDragActive(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragActive(false);
          acceptFile(e.dataTransfer.files?.[0]);
        }}
        className={cn(
          "flex cursor-pointer items-center gap-3 rounded-xl border-2 border-dashed px-4 py-3 transition-colors",
          dragActive ? "border-sky-500 bg-sky-50" : "border-zinc-300 bg-white hover:border-zinc-400",
        )}
      >
        <ImagePlus className="h-6 w-6 shrink-0 text-zinc-500" />
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-medium text-zinc-800">
            {imageName ?? "Drop an inspection photo, or click to browse"}
          </p>
          <p className="text-xs text-zinc-500">PNG / JPEG — processed server-side (max 2048px edge)</p>
        </div>
        {hasImage && (
          <button
            type="button"
            aria-label="Remove image"
            onClick={(e) => { e.stopPropagation(); onClearImage(); }}
            className="rounded-md p-1.5 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700"
          >
            <X className="h-4 w-4" />
          </button>
        )}
        <input
          ref={fileRef}
          type="file"
          accept="image/*"
          className="hidden"
          onChange={(e) => acceptFile(e.target.files?.[0])}
        />
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => (recording ? stopRecording() : void startRecording())}
          className={cn(
            "inline-flex items-center gap-2 rounded-full px-4 py-2 text-sm font-semibold text-white transition-colors",
            recording ? "bg-zinc-800 hover:bg-zinc-700" : "bg-red-500 hover:bg-red-600",
          )}
        >
          {recording ? <Square className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
          {recording ? "Stop" : "Record voice query"}
        </button>
        {recording && (
          <span className="inline-flex items-center gap-2 text-sm font-medium text-red-600">
            <span className="h-2.5 w-2.5 animate-pulse rounded-full bg-red-500" />
            {formatSeconds(seconds)}
            <span className="flex items-end gap-[3px]" aria-hidden>
              {BAR_HEIGHTS.map((h, i) => (
                <span key={i} className="eq-bar w-[3px] rounded bg-red-400" style={{ height: h * 0.6, animationDelay: `${i * 70}ms` }} />
              ))}
            </span>
          </span>
        )}
        {!recording && audioUrl && (
          <span className="inline-flex items-center gap-2">
            <audio src={audioUrl} controls className="h-8 max-w-[220px]" />
            <button type="button" onClick={clearAudio} aria-label="Discard recording" className="rounded-md p-1.5 text-zinc-400 hover:bg-zinc-100 hover:text-red-600">
              <Trash2 className="h-4 w-4" />
            </button>
          </span>
        )}
        <button
          type="button"
          onClick={() => void buildDemoImage().then(onImage)}
          className="inline-flex items-center gap-2 rounded-full border border-zinc-300 bg-white px-4 py-2 text-sm font-semibold text-zinc-700 hover:bg-zinc-50"
        >
          <Wand2 className="h-4 w-4" /> Load demo image
        </button>
        <div className="ml-auto flex gap-2">
          {streaming && (
            <button type="button" onClick={onStop} className="inline-flex items-center gap-2 rounded-full border border-red-200 bg-red-50 px-4 py-2 text-sm font-semibold text-red-700 hover:bg-red-100">
              <Square className="h-4 w-4" /> Stop
            </button>
          )}
          <button
            type="button"
            onClick={onAnalyze}
            disabled={!hasImage || streaming}
            className="inline-flex items-center gap-2 rounded-full bg-zinc-900 px-5 py-2 text-sm font-semibold text-white hover:bg-zinc-700 disabled:cursor-not-allowed disabled:opacity-40"
          >
            <Sparkles className="h-4 w-4" /> Analyze
          </button>
        </div>
      </div>

      <label className="block">
        <span className="mb-1 block text-xs font-semibold uppercase tracking-wide text-zinc-500">
          Text query (fallback / clarification)
        </span>
        <textarea
          value={query}
          onChange={(e) => onQueryChange(e.target.value)}
          rows={2}
          className="w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm text-zinc-800 outline-none focus:border-sky-500 focus:ring-2 focus:ring-sky-100"
          placeholder="e.g. Highlight the cracked support beam and rate severity…"
        />
      </label>
    </div>
  );
}
