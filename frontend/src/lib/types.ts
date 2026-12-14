export type Severity = "LOW" | "MED" | "HIGH";

/** box_2d order: [ymin, xmin, ymax, xmax], normalized integers 0..1000. */
export interface GroundedBox {
  label: string;
  box_2d: [number, number, number, number];
  severity: Severity;
}

export interface SseMeta {
  type: "transcription";
  text: string;
  audio_ms: number;
  mode: "mock" | "live" | string;
  provider?: string;
  model?: string;
}

export interface SseText {
  type: "text";
  delta: string;
}

export interface SseBox {
  type: "box";
  label: string;
  box_2d: [number, number, number, number];
  severity: Severity;
}

export interface SseDone {
  type: "done";
  audio_ms: number;
  ttft_ms: number;
  total_ms: number;
  mode: "mock" | "live" | string;
  provider?: string;
  model?: string;
}

export interface SseError {
  type: "error";
  message: string;
}

export interface Timings {
  audioMs: number | null;
  ttftMs: number | null;
  totalMs: number | null;
}

export type StreamStatus = "idle" | "streaming" | "done" | "error";
