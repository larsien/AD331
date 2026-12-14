# Week 8 — Full-Stack Multimodal Application with Visual Grounding, Audio Ingestion & Real-Time Streaming

An **Automated Field Inspection & Insurance Damage Assessment Assistant**: upload a photo (damaged infrastructure, UI screenshot, document), optionally speak a query into the browser microphone, and watch a Vision-Language Model stream a natural-language analysis **while labeled bounding boxes snap onto the image in real time**.

Pipeline: `Next.js (browser) → FastAPI multipart ingest → Pillow downsampling + local faster-whisper transcription → Codex CLI App Server vision grounding → SSE stream (meta/text/box/done events) → React SVG GroundingCanvas with letterbox-aware coordinate projection`.

The Docker Compose demo uses **Codex CLI with ChatGPT sign-in** for vision and **faster-whisper `base` on CPU INT8** for transcription. Compose defaults to `MOCK_MODE=false`. If provider setup is incomplete, `/health` reports `configured: false` and an analysis request emits an SSE `error` event.

## System architecture

```mermaid
sequenceDiagram
    actor User
    participant FE as Next.js client (MediaUploader)
    participant API as FastAPI /api/analyze
    participant ASR as STT (local faster-whisper / Whisper API)
    participant VLM as Codex CLI App Server
    participant FE2 as GroundingCanvas + StreamingConsole

    User->>FE: drop image + record voice (MediaRecorder, audio/webm;codecs=opus) or type query
    FE->>API: POST multipart (image, audio?, query)
    API->>API: Pillow: EXIF transpose, RGB, downsample longest edge ≤2048, base64 JPEG
    API->>ASR: audio bytes with correct .webm filename/mime
    ASR-->>API: transcript text (audio_ms measured)
    API-->>FE: SSE event: meta {transcription, audio_ms, mode}
    API->>VLM: image data-URL + fused prompt (voice intent + instructions)
    loop streaming tokens
        VLM-->>API: text deltas (may split <box …/> tags across chunks)
        API->>API: BoxTagParser buffering: strip complete tags, hold partials
        API-->>FE: SSE event: text {delta}
        API-->>FE: SSE event: box {label, box_2d:[ymin,xmin,ymax,xmax], severity}
        FE->>FE2: Append text and draw each projected box as it arrives
    end
    API-->>FE: SSE event: done {audio_ms, ttft_ms, total_ms, mode}
    FE2->>FE2: append text char-stream; project boxes [0,1000] → pixels via natural vs client size + letterbox offset; draw SVG rect+label
    User->>FE2: hover box → metadata card; resize window → boxes re-project, no drift
```

## Repository layout

```
multimodal-grounding-app/
├── docker-compose.yml            # backend :8000 + frontend :3000
├── ai_prompt_log.md              # initial prompt, draft audit (3 bugs + diffs), fixes
├── backend/
│   ├── pyproject.toml            # uv, Python 3.11
│   ├── .env.example
│   ├── Dockerfile
│   ├── src/
│   │   ├── main.py               # FastAPI app, CORS, /health, POST /api/analyze (SSE)
│   │   ├── schemas.py            # GroundedBox [0,1000] validators, stream payloads
│   │   ├── media_processor.py    # Pillow EXIF/RGB/downsample; WebM audio payload prep
│   │   └── multimodal_engine.py  # VLM prompt, chunk-safe <box> parser, Whisper, mock engine
│   └── tests/                    # test_media.py, test_streaming.py
└── frontend/
    ├── package.json              # Next.js 14, React 18, TS, Tailwind 3, lucide-react
    ├── Dockerfile
    ├── src/
    │   ├── app/page.tsx          # dashboard composition + stream state
    │   ├── components/
    │   │   ├── MediaUploader.tsx     # drag&drop image, MediaRecorder mic, demo image
    │   │   ├── GroundingCanvas.tsx   # SVG overlay, ResizeObserver, hover metadata
    │   │   └── StreamingConsole.tsx  # live text, transcription, latency bars
    │   └── lib/
    │       ├── coordinate.ts     # letterbox-aware [0,1000] → pixel projection (pure, tested)
    │       └── sse_client.ts     # fetch + ReadableStream SSE parser (buffered)
    └── tests/                    # coordinate.test.ts (vitest), e2e_smoke.spec.ts (Playwright)
```

## Visual grounding specification

- **Coordinate scale:** integers `0..1000`, order **`[ymin, xmin, ymax, xmax]`** (y first) everywhere: VLM `<box>` tags, SSE `box_2d`, frontend `GroundedBox`. Backend Pydantic validation enforces `0 ≤ c ≤ 1000`, `ymin < ymax`, `xmin < xmax`; invalid boxes are dropped.
- **Parsing (chunk-safe):** LLM tokens arrive in arbitrary chunk boundaries, so a `<box label='crack' ymin='12` / `0' … />` tag can split mid-attribute. `multimodal_engine.BoxTagParser` accumulates a buffer, extracts only *complete* tags, strips them from the text stream, and holds any trailing incomplete `<…` fragment until the next chunk (or flush at EOS). Mock mode deliberately splits a tag to prove this.
- **Projection (letterbox-aware):** the image is rendered with `object-fit: contain`, which centers it with possible empty margins. Boxes must map to the *rendered image rect*, not the container:
  `scale = min(clientW/naturalW, clientH/naturalH)`, `rw = naturalW·scale`, `rh = naturalH·scale`, `ox = (clientW−rw)/2`, `oy = (clientH−rh)/2`, then `x = ox + xmin/1000·rw`, `y = oy + ymin/1000·rh` (analogous for max). `coordinate.ts` implements this purely; `GroundingCanvas` recomputes on every container resize (`ResizeObserver`) and image load (`naturalWidth/Height`), so boxes track the underlying pixels at any window size. The canonical test: box `[100,200,500,600]` on a 1000×1000 image in a 500×500 container → pixel corners `[50,100,250,300]`.
- **Severity colors:** `HIGH` red, `MED` amber, `LOW` green; label chip shows `label · severity`; hover/click selects a box and shows raw coordinates + severity in a metadata card.

## SSE protocol (`POST /api/analyze`, `text/event-stream`)

| Event | Data | Meaning |
|---|---|---|
| `meta` | `{type:"transcription", text, audio_ms, mode}` | Whisper transcript (or typed query) — emitted first |
| `text` | `{type:"text", delta}` | analysis token delta (box tags stripped) |
| `box` | `{type:"box", label, box_2d:[ymin,xmin,ymax,xmax], severity}` | one grounded region, emitted as its tag completes |
| `done` | `{type:"done", audio_ms, ttft_ms, total_ms, mode}` | timings; TTFT = first text delta |
| `error` | `{type:"error", message}` | processing failure |

Image preprocessing and local transcription run in `asyncio.to_thread`. The backend reads Codex App Server message deltas asynchronously over stdio and routes them through the same chunk-safe parser as the OpenAI-compatible provider. [Codex App Server protocol](https://developers.openai.com/codex/app-server)

## Historical Ember provider evaluation

This evaluation predates the Docker Compose switch to Codex CLI. The OpenAI-compatible adapter remains available for direct development use.

Selection order per assignment update: **(1) Ember 1.1 Max → (2) other Meta → (3) Gemini → (4) local VLM → (5) GPT-4o only if credentialed.** Discovery found an OpenRouter credential configured for this machine (value never printed/committed) and local Ollama models including `qwen2.5vl:7b`; inference stopped at the first fully passing provider:

| Test (known-position 1000×1000 UI sample: blue header `[0,0,120,1000]`, red BUY button `[750,700,900,950]`) | Ember 1.1 result |
|---|---|
| Auth + model listing (`GET /api/v1/models`) | `200`; `meta/muse-ember-1.1:free` listed, `input_modalities` includes `image` |
| Text generation | `200`, exact reply |
| Image understanding | Correctly described header bar, green circle, red BUY NOW button |
| Grounding accuracy | Smoke: `[750,700,900,950]` — **error 0**. Integrated: header `[0,0,122,1000]`, button `[749,699,902,951]` — **error ≤2** |
| Genuine streaming | SSE chunks arrive incrementally at the app layer (parser per chunk); note Ember *reasoning* precedes content, so content chunks can arrive in a burst after TTFT (observed TTFT 5–16 s on the free tier) |
| Paid variant `meta/muse-ember` | `403 openrouter_key_limit` ($0 key limit) — documented failure, not used |

**Selected runtime:** `VLM_PROVIDER=openai-compatible`, `VLM_MODEL=meta/muse-ember-1.1:free`, `VLM_BASE_URL=https://openrouter.ai/api/v1`, `VLM_API_KEY` from env (OpenRouter). The same adapter serves any OpenAI-compatible endpoint (OpenAI, Gemini's compat API, local Ollama `/v1` via `VLM_PROVIDER=ollama`); no other provider adapters were built because Ember passed first. Production trap found live: Ember is a reasoning model — at `max_tokens=900` it exhausts the budget thinking (`finish_reason=length`, empty content); `max_tokens=3000` completes normally (see `multimodal_engine.stream_live`).

**Audio (decoupled STT):** `STT_PROVIDER=faster-whisper` (default) — `base` model, CPU INT8, loaded once per process, inference in `asyncio.to_thread`; browser WebM/Opus decoded via PyAV (custom decode mirroring faster-whisper's, minus the `metadata_errors` kwarg removed in PyAV 19 — see ai_prompt_log). Measured `audio_ms` 1166–2861 ms in live runs. `STT_PROVIDER=openai` selects the Whisper API instead.

**Integrated live evidence** (`docs/live-evidence-sse.json`, 9 events): spoken WebM query → meta at 2.93 s with transcript *"Locate the red by now button at the bottom right and describe the blue header bar at the top"* (ASR hears "BUY NOW" as "by now"; semantics intact) → text deltas → **2 box events at 8.19 s, before `done`** → browser render verified with hover/resize (screenshot in session; badge `LIVE · openai-compatible · meta/muse-ember-1.1:free`).

**Known limitations:** free-tier latency/rate limits; reasoning-burst chunk arrival; paid Ember variant blocked by the discovered key's $0 limit (raise it at OpenRouter to use `meta/muse-ember`); Gemini/local-VLM inference not evaluated because Ember passed at step 1 (local `qwen2.5vl:7b` is discovered and selectable via `VLM_PROVIDER=ollama`).

## Installation and setup

### Backend (uv, Python 3.11)

1. From the repository root, run `cd backend` and `uv sync`.
2. For the live Codex setup, install the Codex CLI and sign in with `codex login`. The local faster-whisper model downloads on first use.
3. Start FastAPI and check the [health endpoint](http://localhost:8000/health).

   ```bash
   MOCK_MODE=false VLM_PROVIDER=codex VLM_MODEL= STT_PROVIDER=faster-whisper \
     uv run uvicorn src.main:app --reload --port 8000
   ```

For an OpenAI-compatible VLM, copy `.env.example` to `.env` in `backend/` and set the provider URL, model ID, and API key. The sample configuration targets Ember through OpenRouter.

### Frontend (pnpm)

1. In a separate terminal, run `cd frontend` from the repository root and install dependencies with `pnpm install --frozen-lockfile`.
2. Copy the local API configuration with `cp .env.example .env.local`. The default API URL is `http://127.0.0.1:8000`.
3. Run `pnpm dev` and open [http://localhost:3000](http://localhost:3000).

### Local Docker Compose Demo

Start both services, then sign in to Codex inside the local backend container. The services bind to the host loopback interface. [Codex authentication for headless environments](https://developers.openai.com/codex/auth#login-on-headless-devices)

```bash
docker compose up -d --build
docker compose exec backend codex login --device-auth
docker compose ps
curl -fsS http://localhost:8000/health
```

Open the frontend at http://localhost:3000. The backend is at http://localhost:8000. Before running a live analysis, check that `/health` reports `mode: "live"`, `provider: "codex"`, and `configured: true`. Compose stores the Codex sign-in and the faster-whisper model in separate local volumes. The first transcription may download the Whisper model.

No image handy? Click **Load demo image** in the uploader — it synthesizes a 1200×900 inspection scene (cracked beam upper-left, leaking conduit right) whose regions align with the mock boxes.

## Environment variables

| Variable | Where | Default | Description |
|---|---|---|---|
| `MOCK_MODE` | backend | `false` in `.env.example`; tests force `true` | explicit deterministic mock for VLM+STT; live never falls back to it |
| `VLM_PROVIDER` | backend | `codex` in Compose | `codex`, `openai-compatible`, `ollama`, `openai`, or `mock` |
| `VLM_MODEL` | backend | Codex CLI default in Compose | Optional model override for Codex. Set explicitly for an API provider. |
| `VLM_BASE_URL` | backend | empty in Compose | Required for `openai-compatible`. Ollama defaults to `http://127.0.0.1:11434/v1`. |
| `VLM_API_KEY` | backend | empty in Compose | Required for OpenRouter and other authenticated API providers. `OPENAI_API_KEY` is the fallback. Codex uses ChatGPT sign-in. |
| `STT_PROVIDER` | backend | `faster-whisper` | `faster-whisper` (local), `openai` (Whisper API), or `mock` |
| `STT_MODEL` | backend | `base` (local) / `whisper-1` (openai) | local model size or API model |
| `STT_BASE_URL` / `STT_API_KEY` | backend | empty | For `STT_PROVIDER=openai`. The hosted Whisper API requires `STT_API_KEY` or `OPENAI_API_KEY`. Local faster-whisper requires no API key. |
| Backend port | Uvicorn / Compose | `8000` | Set Uvicorn's `--port` for a direct run or change the Compose port mapping. |
| Frontend port | Next.js / Compose | `3000` | Set Next.js's `--port` for a direct run or change the Compose port mapping. |
| `CORS_ORIGINS` | backend | `http://localhost:3000,http://127.0.0.1:3000` | comma-separated allowed frontend origins |
| `NEXT_PUBLIC_API_URL` | frontend | `http://127.0.0.1:8000` | backend base URL (build-time for Next; explicit IPv4 avoids macOS `localhost`→`::1` resolution against uvicorn's IPv4 bind) |

## Execution commands

```bash
# From the repository root
(cd backend && uv run pytest -v)
pnpm --dir frontend test
pnpm --dir frontend typecheck
pnpm --dir frontend build
```

For local development, start each server with the commands in [Installation and setup](#installation-and-setup). To discover the two browser smoke tests, run `pnpm --dir frontend test:e2e --list`. The smoke suite expects the frontend on port 3000 and a dedicated QA backend in mock mode on port 8000. The final QA report records the equivalent scenarios run with ego-browser.

## AI audit log summary

See **[ai_prompt_log.md](ai_prompt_log.md)** for the initial generation prompt and the audit. Three draft flaws were found and fixed with before/after diffs: (1) CSS-percentage boxes on the *container* drifting under `object-fit: contain` letterboxing → natural/client-size projection with offsets; (2) per-chunk regex parsing that loses `<box>` tags split across streaming chunks → accumulating buffer parser; (3) browser WebM audio sent to Whisper as `audio.wav` → extension/mime derived from the actual `audio/webm;codecs=opus` content type (`audio.webm`). A fourth hardening caps image memory via 2048px downsampling before base64 encoding.

## Deployment notes

The submission uses **Local Docker Compose Demo**. Both images built successfully, both services were running, and the frontend and backend health endpoint returned HTTP 200. The backend container reported `MOCK_MODE=false`, `STT_PROVIDER=faster-whisper`, and `STT_MODEL=base`. [Compose status](results/evidence/docker-compose-demo/compose-status.txt) · [HTTP checks](results/evidence/docker-compose-demo/http-health.json) · [runtime settings](results/evidence/docker-compose-demo/runtime-settings.json)

The browser analyzed the built-in inspection image and recorded synthetic speech through its WebM/Opus MediaRecorder. faster-whisper returned the spoken query in 4.47 seconds, and Codex CLI selected GPT-6.3 Astra (`gpt-6.3-astra`). The browser received `meta`, incremental `text`, two `box` events, and `done` over SSE. The first text arrived at about 10.9 seconds, and the request completed in about 13.0 seconds. [Live SSE trace](results/evidence/docker-compose-demo/live-sse.json) · [model log](results/evidence/docker-compose-demo/model-log.txt)

The beam-crack box was rated HIGH and the water-stain box MED. Hover displayed the label, severity, and normalized coordinates. Both boxes matched the expected SVG projection within one pixel at desktop (1728 px) and mobile (390 px) viewport widths. [Browser measurements](results/evidence/docker-compose-demo/browser-layout.json) · [desktop screenshot](results/evidence/docker-compose-demo/desktop-live.png) · [mobile screenshot](results/evidence/docker-compose-demo/mobile-live.png)

## Submission template

The [final Week 8 QA report](docs/FINAL_QA_REPORT.md) records the live Compose acceptance run and its evidence. GPT-6.3 Astra matched all four expected boxes across three controlled synthetic images. The absent-object case emitted zero boxes, and the injected provider failure ended with an SSE error without mock output. The report includes the measured latencies and the native browser-runner coverage gap.

```markdown
### Week 8 Hands-On Assignment Submission

* **Student Name:** Lionel Kim Park
* **GitHub Repository URL:** https://github.com/larsien/AD331/tree/larsien/multimodal-grounding-app
* **Live Deployment URL (Frontend):** Local Docker Compose demo at http://localhost:3000.
* **Live Deployment URL (Backend):** Local Docker Compose demo at http://localhost:8000. Health check at http://localhost:8000/health.
* **YouTube Video Link:** Not submitted (duration N/A). The required 5–7 minute walkthrough is missing.
* **Vision-Language Model Used:** GPT-6.3 Astra (`gpt-6.3-astra`) via Codex CLI and ChatGPT sign-in, with `MOCK_MODE=false`.
* **Audio Pipeline:** Browser MediaRecorder (WebM/Opus) → FastAPI → local faster-whisper transcription (`base`, CPU INT8).
* **Coordinate Scale Implemented:** [0, 1000] normalized scale in `[ymin, xmin, ymax, xmax]` order, with dynamic, letterbox-aware SVG scaling in React GroundingCanvas.
```

---

*Previous AD331 assignment (Seattle Tax & Bill Manager harness) preserved under `docs/week8/` and the untouched root `src/`, `tests/`, `data/`, `docs/` trees on this branch.*
