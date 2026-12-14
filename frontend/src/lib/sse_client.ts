import type { SseBox, SseDone, SseError, SseMeta, SseText } from "./types";

export interface AnalyzeInput {
  image: File;
  audio: Blob | null;
  query: string;
}

export interface AnalyzeHandlers {
  onMeta: (meta: SseMeta) => void;
  onText: (event: SseText) => void;
  onBox: (box: SseBox) => void;
  onDone: (done: SseDone) => void;
  onError: (message: string) => void;
}

function apiUrl(): string {
  // Explicit IPv4: on macOS "localhost" may resolve to ::1 while uvicorn
  // binds 127.0.0.1 by default, which makes browser fetch fail outright.
  return process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";
}

function dispatch(block: string, handlers: AnalyzeHandlers): void {
  let event = "";
  const dataLines: string[] = [];
  for (const line of block.split("\n")) {
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
  }
  if (dataLines.length === 0) return;
  let payload: unknown;
  try {
    payload = JSON.parse(dataLines.join("\n"));
  } catch {
    return; // ignore keep-alive / partial frames
  }
  if (typeof payload !== "object" || payload === null) return;
  const kind = event || (payload as { type?: string }).type || "";
  const p = payload as Record<string, unknown>;
  switch (kind) {
    case "meta":
      handlers.onMeta(payload as unknown as SseMeta);
      break;
    case "text":
      handlers.onText(payload as unknown as SseText);
      break;
    case "box":
      handlers.onBox({
        type: "box",
        label: String(p.label ?? ""),
        box_2d: p.box_2d as SseBox["box_2d"],
        severity: (p.severity as SseBox["severity"]) ?? "LOW",
      });
      break;
    case "done":
      handlers.onDone(payload as unknown as SseDone);
      break;
    case "error":
      handlers.onError(String(p.message ?? "stream error"));
      break;
  }
}

/**
 * POST multipart (image, optional audio, query) and consume the SSE stream.
 * Parsing buffers on blank-line boundaries (handling \n and \r\n), so event
 * payloads split across network chunks are reassembled before dispatch.
 */
export async function analyzeMultimodal(
  input: AnalyzeInput,
  handlers: AnalyzeHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const form = new FormData();
  form.append("image", input.image);
  if (input.audio) {
    const type = input.audio.type || "audio/webm;codecs=opus";
    form.append("audio", new File([input.audio], "audio.webm", { type }), "audio.webm");
  }
  if (input.query.trim()) form.append("query", input.query);

  const res = await fetch(`${apiUrl()}/api/analyze`, {
    method: "POST",
    body: form,
    signal,
    headers: { Accept: "text/event-stream" },
  });
  if (!res.ok) throw new Error(`analyze failed: HTTP ${res.status} ${res.statusText}`);
  if (!res.body) throw new Error("analyze failed: empty response body");

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
    let idx = buffer.indexOf("\n\n");
    while (idx >= 0) {
      dispatch(buffer.slice(0, idx), handlers);
      buffer = buffer.slice(idx + 2);
      idx = buffer.indexOf("\n\n");
    }
  }
  buffer += decoder.decode().replace(/\r\n/g, "\n");
  if (buffer.trim()) dispatch(buffer, handlers);
}

export type { SseError };
