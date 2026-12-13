# Architecture

See the Mermaid diagram in the root README. The generator contract deliberately includes only the system prompt, query, and fixed context. A fresh ephemeral Codex invocation runs in a temporary directory with read-only sandboxing, no approval prompts, and shell tools, hooks, and web search disabled through the verified CLI. The prompt also requests a text-only answer. The provider captures the final message and extracts the reported model from Codex's session output.

The judge receives the query, indexed context chunks, the reference answer, the generated answer, and the rubric. Ollama supplies a structured response at temperature 0.0. Per-claim evidence references must point to existing chunks. Supported and contradicted claims require evidence. The rubric is responsible for deciding whether cited evidence substantively supports or contradicts each claim. Fixed-context relevance annotations serve only the deterministic context precision calculation and are not shown to either provider.

Case orchestration holds a case slot across generation and judgment. Generator and judge slots are acquired independently per attempt and released during exponential backoff. Up to two retries follow a transient failure. The evaluator preserves completed cases and unsuccessful case details in input order. Permanent provider errors are never retried. Quality is calculated only after a structurally valid assessment. Aggregations and gate checks run in Python.

Storage uses atomic JSON replacement. Baseline updates are explicit and require a complete passing live run outside a pull request. Baseline metadata tracks observed models, judge digest, rubric, frozen dataset, and gate settings. The report skips deltas when inputs are incompatible. The dashboard consumes the same persisted results and gate function and does not call either provider.

The judge protocol returns structured claims. Python computes the final JudgeScore from that output and the case annotations. This keeps contextual ranking and numeric score calculation out of the model provider.
