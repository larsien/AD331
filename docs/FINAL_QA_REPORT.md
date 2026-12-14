# AD331 Week 8 final QA report

**Acceptance run:** December 14, 2026 UTC. The Docker Desktop engine initially stopped after a disk-space error. Restarting it restored the existing Compose project, and the results below were collected on that stack after recovery.

**Environment:** Local Docker Compose Demo at [frontend](http://localhost:3000) and [backend](http://localhost:8000). At the user's direction, the live run used GPT-6.3 Astra (`gpt-6.3-astra`) through ChatGPT/Codex CLI. Ember through OpenRouter was **NOT VERIFIED** in this run. The backend used local faster-whisper `base` and reported `MOCK_MODE=false`. [Compose status](evidence/docker-compose-status.txt) · [frontend probe](evidence/frontend-health.txt) · [backend health](evidence/backend-health.json) · [runtime settings](evidence/runtime-settings.json) · [model log](evidence/live-model-log.txt)

## Acceptance criteria

| # | Check | Status | Observed result |
|---|---|---|---|
| 1 | Container status and backend health | PASS | Both services were running and both HTTP probes returned 200. |
| 2 | Actual live VLM configuration | PASS | Both health and completed SSE responses reported live Codex. The backend logged `gpt-6.3-astra`. |
| 3 | Single-object grounding | PASS | The square fixture returned one red-rectangle box. [Trace](evidence/sse/square-single.json) |
| 4 | Multiple-object grounding | PASS | The portrait fixture returned one blue box and one green box. [Trace](evidence/sse/portrait-multiple.json) |
| 5 | Image plus WebM audio | PASS | One multipart request sent a landscape image, WebM/Opus speech, and a distinct typed fallback. It returned a yellow-rectangle box and completed. [Trace](evidence/sse/landscape-audio.json) |
| 6 | Actual speech transcription | PASS | faster-whisper returned “Locate the yellow rectangle and draw exactly one box around it.” The spoken query replaced the typed fallback. The server measured 1,774 ms. [Trace](evidence/sse/landscape-audio.json) |
| 7 | Incremental SSE text and boxes | PASS | The three positive fixtures delivered text over 15, 20, and 16 separate client reads. Each delivered its box events before `done`. [Raw streams and receive timestamps](evidence/sse/) |
| 8 | Portrait and landscape projection | PASS | Live boxes projected onto the visible image in both orientations. [Portrait measurements](evidence/browser-portrait.json) · [landscape measurements](evidence/browser-landscape.json) |
| 9 | Responsive resizing | PASS | At 1,728 px and 390 px viewport widths, every measured SVG box edge matched the expected image-relative position within one CSS pixel. |
| 10 | Hover metadata and visibility | PASS | Hover showed the selected label, severity, and normalized coordinates. Turning boxes off removed the rectangles, and turning them on restored the same boxes. The previously selected metadata card remained visible while rectangles were hidden. [Portrait interaction evidence](evidence/browser-portrait.json) |
| 11 | Nonexistent-object query | PASS | The request for a striped purple triangle completed with zero box events and stated that the object was absent. [Trace](evidence/sse/nonexistent.json) |
| 12 | Invalid input and provider failure | PASS | Missing image returned HTTP 422. Corrupt image emitted an SSE `error`. A disposable Compose backend pointed at an unreachable local provider emitted a connection `error`. [Missing image](evidence/sse/missing-image.json) · [corrupt image](evidence/sse/invalid-image.json) · [provider failure](evidence/sse/provider-connection-failure.json) |
| 13 | No silent mock fallback | PASS | The provider-failure stream stayed in live mode and emitted only `meta` and `error`. It produced no text, boxes, or `done`. [Failure trace](evidence/sse/provider-connection-failure.json) |
| 14 | All backend and frontend automated tests | NOT VERIFIED | Backend pytest passed 15/15 and frontend Vitest passed 4/4. Playwright initially failed discovery by importing a Vitest file. A dedicated Playwright config now discovers both smoke tests and supplies the localhost base URL. Both scenarios passed with ego-browser and a separate mock Compose backend. The native Playwright browser run was not executed because this workspace requires ego-browser for browser QA. [Backend tests](evidence/backend-tests.txt) · [frontend unit tests](evidence/frontend-tests.txt) · [browser smoke](evidence/browser-smoke.json) · [discovery before](evidence/frontend-e2e-discovery-before.txt) · [discovery after](evidence/frontend-e2e-discovery.txt) |
| 15 | TypeScript and production build | PASS | `pnpm typecheck` and `pnpm build` exited successfully. [TypeScript](evidence/frontend-typecheck.txt) · [production build](evidence/frontend-build.txt) |

## Controlled grounding results

The fixtures are synthetic rectangles with known pixel bounds. Boxes use normalized `[ymin, xmin, ymax, xmax]` coordinates from 0 to 1000. IoU is intersection area divided by union area. Maximum deviation is the largest absolute difference among the four normalized coordinates. These measurements describe the fixtures only and do not estimate general model accuracy.

| Image | Object | Ground truth | Prediction | IoU | Max deviation |
|---|---|---|---|---:|---:|
| Square, 1000 × 1000 | Red rectangle | [250, 150, 550, 450] | [250, 150, 550, 450] | 1.000 | 0 |
| Portrait, 600 × 1000 | Blue rectangle | [100, 100, 350, 500] | [100, 100, 350, 500] | 1.000 | 0 |
| Portrait, 600 × 1000 | Green rectangle | [600, 500, 850, 900] | [600, 500, 850, 900] | 1.000 | 0 |
| Landscape, 1200 × 800 | Yellow rectangle | [200, 500, 650, 900] | [200, 500, 650, 900] | 1.000 | 0 |
| Square, absent-object query | Striped purple triangle | None | None | N/A | N/A |

| Request | Audio transcription (ms) | First text (ms) | First box (ms) | Total response (ms) |
|---|---:|---:|---:|---:|
| Square, single object | N/A | 5,177 | 5,229 | 5,314 |
| Portrait, multiple objects | N/A | 4,953 | 5,851 | 6,105 |
| Landscape with WebM/Opus | 1,774 | 6,883 | 7,570 | 7,649 |
| Absent-object query | N/A | 3,870 | N/A | 4,101 |

First text, first box, and total duration are client wall-clock measurements from before POST, rounded to the nearest millisecond. The backend measures transcription separately. [Fixtures and ground truth](evidence/fixtures/) · [machine-readable evaluation](evidence/grounding-evaluation.json) · [raw SSE and per-event timestamps](evidence/sse/)

**Browser screenshots:** [portrait desktop](evidence/portrait-desktop.png) · [portrait mobile](evidence/portrait-mobile.png) · [landscape desktop](evidence/landscape-desktop.png) · [landscape mobile](evidence/landscape-mobile.png). These layout runs used typed queries. The separate multipart WebM run is documented in the [audio SSE trace](evidence/sse/landscape-audio.json).

## Submission readiness

The approved Codex deployment passed live application acceptance on Compose. The report records one verification gap for the native browser test runner. The required YouTube walkthrough is still missing. The only code change was the browser test-runner configuration.
