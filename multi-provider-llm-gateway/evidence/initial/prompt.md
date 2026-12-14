Write a first-pass Python core for AD331's unified async LLM gateway. Implement
an async generator that normalizes OpenAI Chat Completions and Anthropic
Messages streaming, emits incremental text and final usage/cost/latency, and
takes provider keys from the server environment. Use official async SDKs,
monotonic timing and model-specific rates. Keep this first pass focused on
the core stream so it can be independently audited before wiring FastAPI.
